import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import unicodedata
from unittest.mock import patch

from packreceipt.core import SCHEMA, compare
from packreceipt.report import render, path_text


def manifest(entries):
    return {"schema": SCHEMA, "algorithm": "sha256", "label": "fixture",
            "files": [{"path": path, "size": len(data),
                       "sha256": hashlib.sha256(data).hexdigest()}
                      for path, data in entries]}


class CompactReportTests(unittest.TestCase):
    def test_unchanged_rows_omitted_without_changing_counts(self):
        old = manifest([("old.txt", b"x"), ("keep.txt", b"y")])
        new = manifest([("new.txt", b"z"), ("keep.txt", b"y")])
        result = compare(old, new)
        full = render(result)
        compact = render(result, changes_only=True)
        self.assertIn('data-kind="unchanged"', full)
        self.assertNotIn('data-kind="unchanged"', compact)
        self.assertNotIn('data-filter="unchanged"', compact)
        self.assertIn("Unchanged files omitted from this HTML report: 1.", compact)
        self.assertIn('data-total="2"', compact)
        self.assertEqual(compact.count('class="file-row '), 2)
        self.assertIn("All listed", compact)
        self.assertIn("new.txt", compact)
        self.assertIn("old.txt", compact)
        self.assertNotIn("keep.txt", compact)
        self.assertEqual(result["counts"]["unchanged"], 1)
        zh = render(result, "zh", changes_only=True)
        self.assertIn("本 HTML 报告未列出 1 个相同文件", zh)

    def test_matching_nonempty_is_not_an_empty_folder(self):
        data = manifest([("keep.txt", b"y")])
        compact = render(compare(data, data), changes_only=True)
        self.assertIn("Folders match", compact)
        self.assertIn("Unchanged files omitted from this HTML report: 1.", compact)
        self.assertNotIn("Both folders contain no regular files.", compact)
        self.assertIn('data-total="0"', compact)

    def test_printable_fast_path_and_report_bytes(self):
        bidi={0x061c,0x200e,0x200f,*range(0x202a,0x202f),*range(0x2066,0x206a)}
        def reference(value):
            chars=[]
            for ch in value:
                if ch in "\r\n\t":chars.append({"\r":r"\r","\n":r"\n","\t":r"\t"}[ch])
                elif unicodedata.category(ch) in {"Cc","Zl","Zp"} or ord(ch) in bidi:chars.append(f"\\u{ord(ch):04x}")
                else:chars.append(ch)
            return "".join(chars)
        # Prove the fast-path implication across the runtime's Unicode scalars.
        for code in range(0x110000):
            ch=chr(code)
            if ch.isprintable() and (unicodedata.category(ch) in {"Cc","Zl","Zp"} or code in bidi):
                self.fail(f"printable escaped scalar U+{code:04X}")
        controls="".join(chr(i) for i in range(160))+"".join(map(chr,sorted(bidi)))+"\u2028\u2029"
        self.assertEqual(path_text(controls),reference(controls))
        self.assertEqual(path_text("中文 Straße & report"),reference("中文 Straße & report"))
        data=manifest([("中文 report.txt",b"a"),("old report.txt",b"b"),("separator\rname.txt",b"c")])
        other=manifest([("中文 report.txt",b"x"),("new report.txt",b"b"),("separator\rname.txt",b"c")])
        result=compare(data,other)
        for lang in ("en","zh"):
            for compact in (True,False):
                with patch("packreceipt.report.path_text",reference):
                    expected=render(result,lang,changes_only=compact)
                self.assertEqual(render(result,lang,changes_only=compact),expected)

    def test_cli_json_result_is_complete_and_exit_unchanged(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            old, new = folder / "old.json", folder / "new.json"
            old.write_text(json.dumps(manifest([("keep", b"x"), ("lost", b"y")])))
            new.write_text(json.dumps(manifest([("keep", b"x")])))
            prefix = [sys.executable, "-m", "packreceipt", "compare", str(old), str(new)]
            reports = []
            for name, flags in (("full", []), ("compact", ["--changes-only"])):
                html, data = folder / (name + ".html"), folder / (name + ".json")
                run = subprocess.run(prefix + ["--html", str(html), "--json", str(data)] + flags,
                                     capture_output=True, text=True)
                self.assertEqual(run.returncode, 1, run.stderr)
                report = json.loads(data.read_text(encoding="utf-8"))
                report.pop("created_at")
                reports.append(report)
            self.assertEqual(*reports)
            self.assertEqual(len(reports[1]["files"]), 2)
