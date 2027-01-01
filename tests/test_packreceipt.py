import contextlib
import hashlib
import io
import json
import os
import random
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from packreceipt.core import ReceiptError, SCHEMA, compare, load_manifest, scan, validate_manifest
from packreceipt.__main__ import main, write_bytes
from packreceipt.report import render


def manifest(entries, label="folder"):
    return {"schema": SCHEMA, "algorithm": "sha256", "label": label, "files": [
        {"path": path, "size": len(content), "sha256": hashlib.sha256(content).hexdigest()}
        for path, content in entries
    ]}


class ReceiptTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        self.root = self.base / "交付"
        self.root.mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def invoke(self, args):
        output = io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
            code = main(args)
        return code, output.getvalue()

    def test_scan_unicode_zero_and_nested_files(self):
        (self.root / "海报").mkdir()
        (self.root / "海报" / "初稿.txt").write_bytes(b"abc")
        (self.root / "empty").write_bytes(b"")
        result = scan(self.root)
        self.assertEqual(result["label"], "交付")
        self.assertEqual([x["path"] for x in result["files"]], ["empty", "海报/初稿.txt"])
        self.assertEqual(result["files"][1]["sha256"], hashlib.sha256(b"abc").hexdigest())
        self.assertNotIn(str(self.base), json.dumps(result, ensure_ascii=False))
        validate_manifest(result)

    def test_scan_empty_folder(self):
        self.assertEqual(scan(self.root)["files"], [])

    def test_scan_does_not_modify_content(self):
        path = self.root / "source.bin"
        path.write_bytes(bytes(range(256)))
        before = (path.read_bytes(), path.stat().st_mtime_ns)
        scan(self.root)
        self.assertEqual(before, (path.read_bytes(), path.stat().st_mtime_ns))

    def test_scan_streams_file_larger_than_chunk(self):
        data = b"1234567890" * 220000
        (self.root / "large.bin").write_bytes(data)
        self.assertEqual(scan(self.root)["files"][0]["sha256"], hashlib.sha256(data).hexdigest())

    def test_reject_symlink_or_windows_junction(self):
        outside = self.base / "outside"
        outside.mkdir()
        (outside / "private.txt").write_text("not delivery", encoding="utf-8")
        link = self.root / "external"
        if os.name == "nt":
            result = subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(outside)], capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)
        else:
            link.symlink_to(outside, target_is_directory=True)
        try:
            with self.assertRaisesRegex(ReceiptError, "reparse points"):
                scan(self.root)
        finally:
            if os.name == "nt":
                os.rmdir(link)
            else:
                link.unlink()
        self.assertTrue((outside / "private.txt").is_file())

    def test_detect_file_modified_during_hash(self):
        path = self.root / "busy.txt"
        path.write_bytes(b"start")
        real = hashlib.sha256

        class EditingHash:
            def __init__(self):
                self.value = real()

            def update(self, chunk):
                self.value.update(chunk)
                path.write_bytes(b"changed while reading")

            def hexdigest(self):
                return self.value.hexdigest()

        with patch("packreceipt.core.hashlib.sha256", EditingHash):
            with self.assertRaisesRegex(ReceiptError, "changed during scan"):
                scan(self.root)

    def test_compare_all_statuses(self):
        before = manifest([("same", b"s"), ("edit", b"a"), ("old/name", b"move"), ("gone", b"g")])
        after = manifest([("same", b"s"), ("edit", b"b"), ("new/name", b"move"), ("new", b"n")])
        result = compare(before, after)
        self.assertEqual(result["counts"], {"modified": 1, "moved": 1, "added": 1, "removed": 1, "unchanged": 1})
        self.assertFalse(result["matches"])

    def test_duplicate_content_does_not_invent_move(self):
        result = compare(manifest([("a", b"x"), ("b", b"x")]), manifest([("c", b"x")]))
        self.assertEqual(result["counts"]["moved"], 0)
        self.assertEqual(result["counts"]["removed"], 2)
        self.assertEqual(result["counts"]["added"], 1)
        self.assertEqual(result["ambiguous_content_groups"][0]["removed"], ["a", "b"])

    def test_same_path_takes_precedence_over_content_matching(self):
        result = compare(manifest([("a", b"x")]), manifest([("a", b"y"), ("b", b"x")]))
        self.assertEqual(result["counts"]["modified"], 1)
        self.assertEqual(result["counts"]["added"], 1)
        self.assertEqual(result["counts"]["moved"], 0)

    def test_compare_exact_order_against_independent_small_oracle(self):
        order = ("modified", "moved", "added", "removed", "unchanged")
        for seed in range(96):
            rng = random.Random(seed)
            paths = [f"目录 {i%3}/file-{i:02d}" for i in range(24)]
            def source():
                entries = [(p, bytes([rng.randrange(7)]) * rng.randrange(1, 4))
                           for p in paths if rng.randrange(3)]
                rng.shuffle(entries)
                return manifest(entries)
            left, right = source(), source()
            def rows(m):
                return {item["path"]: item for item in m["files"]}
            a, b = rows(left), rows(right)
            def content(item):
                return item["sha256"], item["size"]
            expected = []
            def add(status, old=None, new=None):
                expected.append({"status": status, "before": old, "after": new})
            only_a = [item for p,item in a.items() if p not in b]
            only_b = [item for p,item in b.items() if p not in a]
            for p in a.keys() & b.keys():
                add("unchanged" if content(a[p]) == content(b[p]) else "modified", a[p], b[p])
            paired_a, paired_b, ambiguity = set(), set(), []
            for payload in sorted({content(item) for item in only_a+only_b}):
                x = sorted((item for item in only_a if content(item)==payload), key=lambda i:i["path"])
                y = sorted((item for item in only_b if content(item)==payload), key=lambda i:i["path"])
                if len(x)==len(y)==1:
                    add("moved",x[0],y[0]);paired_a.add(x[0]["path"]);paired_b.add(y[0]["path"])
                elif x and y:
                    ambiguity.append({"sha256":payload[0],"removed":[i["path"] for i in x],"added":[i["path"] for i in y]})
            for item in only_a:
                if item["path"] not in paired_a:add("removed",item)
            for item in only_b:
                if item["path"] not in paired_b:add("added",new=item)
            expected.sort(key=lambda r:(order.index(r["status"]),(r["after"] or r["before"])["path"]))
            snapshot=json.dumps((left,right),sort_keys=True)
            report=compare(left,right)
            with self.subTest(seed=seed):
                self.assertEqual(report["files"],expected)
                self.assertEqual(report["ambiguous_content_groups"],ambiguity)
                self.assertEqual(report["counts"],{s:sum(r["status"]==s for r in expected) for s in order})
                self.assertEqual(report["matches"],all(r["status"]=="unchanged" for r in expected))
                self.assertEqual(json.dumps((left,right),sort_keys=True),snapshot)

    def test_changed_bytes_with_same_size_and_mtime_are_detected(self):
        path = self.root / "same-size"
        path.write_bytes(b"aaa")
        timestamp = path.stat().st_mtime_ns
        before = scan(self.root)
        path.write_bytes(b"bbb")
        os.utime(path, ns=(timestamp, timestamp))
        self.assertEqual(compare(before, scan(self.root))["counts"]["modified"], 1)

    def test_large_manifest_parent_conflict_matches_component_oracle(self):
        rng = random.Random(6027)
        paths = ["资料/图纸", "资料/图纸/一层.pdf", "资料/图纸2/a.pdf",
                 "资料/a", "a", "ab/c", "a/b", "a/b/c", "α/β/γ",
                 "α/β", "α/βγ/δ", "a..b", "a..b/c"]
        for _ in range(180):
            chosen = rng.sample(paths, rng.randrange(len(paths) + 1))
            parts = [tuple(path.split("/")) for path in chosen]
            conflict = any(len(a) < len(b) and b[:len(a)] == a
                           for a in parts for b in parts)
            value = manifest([(path, b"x") for path in chosen])
            if conflict:
                with self.assertRaisesRegex(ReceiptError, "file/directory conflict"):
                    validate_manifest(value)
            else:
                self.assertIs(validate_manifest(value), value)
        value = manifest([(f"batch/group-{i // 100}/file-{i}", b"x")
                          for i in range(6000)])
        self.assertIs(validate_manifest(value), value)

    def test_manifest_order_does_not_change_equality(self):
        first = manifest([("a", b"a"), ("b", b"b")])
        other = manifest([("b", b"b"), ("a", b"a")], label="renamed folder")
        self.assertTrue(compare(first, other)["matches"])

    def test_reject_invalid_external_manifest_paths(self):
        for path in ("", "/root", "../x", "a/../b", "a//b", "./a", "C:/x", "C:x", "a\\b", "a/", "a\x00b"):
            with self.subTest(path=path), self.assertRaises(ReceiptError):
                validate_manifest(manifest([(path, b"x")]))

    def test_reject_bad_digest_size_schema_and_duplicate(self):
        valid = manifest([("a", b"a")])
        for change in ({"size": -1}, {"size": True}, {"sha256": "0" * 63}, {"sha256": "X" * 64}):
            value = manifest([("a", b"a")])
            value["files"][0].update(change)
            with self.subTest(change=change), self.assertRaises(ReceiptError):
                validate_manifest(value)
        with self.assertRaises(ReceiptError):
            validate_manifest({**valid, "schema": "unknown"})
        with self.assertRaises(ReceiptError):
            validate_manifest(manifest([("a", b"x"), ("a", b"y")]))
        with self.assertRaises(ReceiptError):
            validate_manifest(manifest([("a", b"x"), ("a/b", b"y")]))

    def test_load_bom_and_invalid_json(self):
        path = self.base / "manifest.json"
        path.write_text(json.dumps(manifest([])), encoding="utf-8-sig")
        self.assertEqual(load_manifest(path)["files"], [])
        path.write_text("{broken", encoding="utf-8")
        with self.assertRaisesRegex(ReceiptError, "JSON"):
            load_manifest(path)

    def test_duplicate_json_members_cannot_accept_wrong_delivery(self):
        (self.root / "actual.txt").write_bytes(b"ok")
        saved = self.base / "receipt.json"
        html, report = self.base / "report.html", self.base / "report.json"
        canonical = json.dumps(manifest([("actual.txt", b"ok")]))
        # Each formerly collapsed to this valid manifest under last-wins
        # JSON parsing. Include an escaped equivalent member spelling.
        variants = (
            canonical.replace('"files":', '"files": [], "files":', 1),
            canonical.replace('"path":', '"path": "expected.txt", "path":', 1),
            canonical.replace('"path":', r'"p\u0061th": "expected.txt", "path":', 1),
            canonical.replace('"sha256":', '"sha256": "' + "0" * 64 + '", "sha256":', 1),
            canonical.replace('"label": "folder"', '"label": "folder", "label": "folder"', 1),
        )
        command = ["verify", str(saved), str(self.root),
                   "--html", str(html), "--json", str(report)]
        for value in variants:
            with self.subTest(value=value):
                saved.write_text(value, encoding="utf-8")
                with self.assertRaisesRegex(ReceiptError, "Duplicate JSON member"):
                    load_manifest(saved)
                code, message = self.invoke(command)
                self.assertEqual(code, 2)
                self.assertIn("Duplicate JSON member", message)
                self.assertFalse(html.exists())
                self.assertFalse(report.exists())
        # Unique fields, arbitrary valid JSON whitespace and the BOM are
        # still accepted; the valid report is not replaced on bad input.
        saved.write_text(canonical, encoding="utf-8-sig")
        self.assertEqual(self.invoke(command)[0], 0)
        previous = html.read_bytes(), report.read_bytes()
        saved.write_text(variants[1], encoding="utf-8")
        self.assertEqual(self.invoke(command + ["--force"])[0], 2)
        self.assertEqual((html.read_bytes(), report.read_bytes()), previous)

    def test_html_escapes_names_and_has_no_remote_resources(self):
        value = manifest([('<img src=x onerror=alert(1)>.txt', b"x")], label='</title><script>alert(1)</script>')
        output = render(compare(value, value), "zh")
        self.assertIn("&lt;img", output)
        self.assertNotIn("<img src=x", output)
        self.assertNotIn("<script>alert(1)", output)
        self.assertIn("Content-Security-Policy", output)
        self.assertNotIn("https://", output)
        self.assertNotIn("<script src=", output)

    def test_cli_verify_good_bad_and_path_change_exit_codes(self):
        (self.root / "file.txt").write_bytes(b"expected")
        saved = self.base / "receipt.json"
        self.assertEqual(self.invoke(["scan", str(self.root), "--out", str(saved)])[0], 0)
        html = self.base / "report.html"
        command = ["verify", str(saved), str(self.root), "--html", str(html)]
        self.assertEqual(self.invoke(command)[0], 0)
        (self.root / "file.txt").rename(self.root / "renamed.txt")
        self.assertEqual(self.invoke(command + ["--force"])[0], 1)
        self.assertIn("Delivery does not match", html.read_text(encoding="utf-8"))
        (self.root / "renamed.txt").write_bytes(b"changed")
        self.assertEqual(self.invoke(command + ["--force"])[0], 1)

    def test_cli_refuses_output_inside_scanned_folder(self):
        code, text = self.invoke(["scan", str(self.root), "--out", str(self.root / "receipt.json")])
        self.assertEqual(code, 2)
        self.assertIn("outside", text)
        self.assertEqual(list(self.root.iterdir()), [])

    def test_cli_refuses_overwrite_and_input_output_alias(self):
        path = self.base / "receipt.json"
        self.assertEqual(self.invoke(["scan", str(self.root), "--out", str(path)])[0], 0)
        self.assertEqual(self.invoke(["scan", str(self.root), "--out", str(path)])[0], 2)
        self.assertEqual(self.invoke(["compare", str(path), str(path), "--html", str(path), "--force"])[0], 2)

    def test_force_refuses_hardlinked_output_before_modifying_inputs(self):
        # Real hardlinks in this test-owned directory, no path tricks involving
        # external data. Different resolved names can still share an inode.
        source = self.root / "source.txt"
        original = b"original input"
        source.write_bytes(original)
        scan_out = self.base / "linked-receipt.json"
        try:
            os.link(source, scan_out)
        except OSError as error:
            self.skipTest(f"hardlinks unavailable in temporary filesystem: {error}")
        self.assertTrue(os.path.samefile(source, scan_out))
        code, message = self.invoke(["scan", str(self.root), "--out", str(scan_out), "--force"])
        self.assertEqual(code, 2)
        self.assertIn("hard link", message)
        self.assertEqual(source.read_bytes(), original)
        self.assertEqual(scan_out.read_bytes(), original)

        saved = self.base / "receipt.json"
        self.assertEqual(self.invoke(["scan", str(self.root), "--out", str(saved)])[0], 0)
        saved_bytes = saved.read_bytes()
        report_alias = self.base / "linked-report.html"
        os.link(saved, report_alias)
        json_out = self.base / "report.json"
        code, message = self.invoke(["verify", str(saved), str(self.root), "--html",
                                     str(report_alias), "--json", str(json_out), "--force"])
        self.assertEqual(code, 2)
        self.assertIn("hard link", message)
        self.assertEqual(saved.read_bytes(), saved_bytes)
        self.assertFalse(json_out.exists())

    def test_force_refuses_two_hardlinked_report_paths(self):
        saved = self.base / "receipt.json"
        saved.write_text(json.dumps(manifest([])), encoding="utf-8")
        html, report = self.base / "output.html", self.base / "output.json"
        html.write_bytes(b"existing")
        try:
            os.link(html, report)
        except OSError as error:
            self.skipTest(f"hardlinks unavailable in temporary filesystem: {error}")
        args = ["compare", str(saved), str(saved), "--html", str(html),
                "--json", str(report), "--force"]
        code, message = self.invoke(args)
        self.assertEqual(code, 2)
        self.assertIn("hard link", message)
        self.assertEqual(html.read_bytes(), b"existing")
        self.assertEqual(report.read_bytes(), b"existing")

    def test_force_open_checks_link_count_before_truncate(self):
        original = self.base / "original.txt"
        alias = self.base / "alias.txt"
        original.write_bytes(b"unchanged")
        try:
            os.link(original, alias)
        except OSError as error:
            self.skipTest(f"hardlinks unavailable in temporary filesystem: {error}")
        with self.assertRaisesRegex(ReceiptError, "hard link"):
            write_bytes(alias, b"replacement", force=True)
        self.assertEqual(original.read_bytes(), b"unchanged")
        self.assertEqual(alias.read_bytes(), b"unchanged")

    def test_cli_refuses_aliased_outputs_before_writing(self):
        path = self.base / "receipt.json"
        path.write_text(json.dumps(manifest([])), encoding="utf-8")
        output = self.base / "result.html"
        code, _ = self.invoke(["compare", str(path), str(path), "--html", str(output), "--json", str(output)])
        self.assertEqual(code, 2)
        self.assertFalse(output.exists())

    def test_non_utf8_paths_leave_new_and_existing_outputs_untouched(self):
        if os.name != "posix" or "\udcff" not in os.fsdecode(b"\xff"):
            self.skipTest("requires a POSIX filesystem with surrogateescape")
        name = self.root / os.fsdecode(b"legacy-\xff.txt")
        name.write_bytes(b"original")
        saved = self.base / "receipt.json"
        code, message = self.invoke(["scan", str(self.root), "--out", str(saved)])
        self.assertEqual(code, 2)
        self.assertIn("UTF-8", message)
        self.assertFalse(saved.exists())
        saved.write_bytes(b"existing")
        code, _ = self.invoke(["scan", str(self.root), "--out", str(saved), "--force"])
        self.assertEqual(code, 2)
        self.assertEqual(saved.read_bytes(), b"existing")
        self.assertEqual(name.read_bytes(), b"original")

    def test_surrogate_manifest_path_and_label_fail_before_reports(self):
        for i, data in enumerate((manifest([("legacy\udcff.txt", b"x")]), manifest([], label="legacy\udcff"))):
            with self.subTest(data=data):
                path = self.base / "invalid.json"
                path.write_text(json.dumps(data), encoding="utf-8")
                html = self.base / f"result-{i}.html"
                report = self.base / f"result-{i}.json"
                code, message = self.invoke(["compare", str(path), str(path), "--html", str(html), "--json", str(report)])
                self.assertEqual(code, 2)
                self.assertIn("UTF-8", message)
                self.assertFalse(html.exists())
                self.assertFalse(report.exists())

    def test_invalid_explicit_label_does_not_create_receipt(self):
        saved = self.base / "receipt.json"
        code, message = self.invoke(["scan", str(self.root), "--out", str(saved), "--label", "legacy\udcff"])
        self.assertEqual(code, 2)
        self.assertIn("UTF-8", message)
        self.assertFalse(saved.exists())

    def test_report_serialization_failure_preserves_both_outputs(self):
        data = manifest([("valid.txt", b"x")])
        data["files"][0]["note"] = "legacy\udcff"
        path = self.base / "extra.json"
        path.write_text(json.dumps(data), encoding="utf-8")
        html, report = self.base / "result.html", self.base / "result.json"
        html.write_bytes(b"old HTML")
        report.write_bytes(b"old JSON")
        code, _ = self.invoke(["compare", str(path), str(path), "--html", str(html), "--json", str(report), "--force"])
        self.assertEqual(code, 2)
        self.assertEqual(html.read_bytes(), b"old HTML")
        self.assertEqual(report.read_bytes(), b"old JSON")

    def test_cli_errors_do_not_create_success_report(self):
        path = self.base / "bad.json"
        path.write_text("[]", encoding="utf-8")
        output = self.base / "report.html"
        code, _ = self.invoke(["compare", str(path), str(path), "--html", str(output)])
        self.assertEqual(code, 2)
        self.assertFalse(output.exists())


if __name__ == "__main__":
    unittest.main()
