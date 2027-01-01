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

    def test_streaming_report_matches_complete_api_and_cli(self):
        from packreceipt.report import iter_render
        from packreceipt.__main__ import main
        from contextlib import redirect_stdout
        import io
        old = manifest([("中文\r.txt", b"x"), ("keep.txt", b"z"),
                        ("old.txt", b"m"), ("old2.txt", b"m"),
                        ("move-old.txt", b"q"), ("mod.txt", b"a")])
        new = manifest([("中文\r.txt", b"x"), ("keep.txt", b"z"),
                        ("new.txt", b"m"), ("move-new.txt", b"q"),
                        ("mod.txt", b"b")])
        with tempfile.TemporaryDirectory() as tmp, patch("packreceipt.core.now",return_value="2027-01-01T00:00:00Z"):
            folder=Path(tmp)
            a,b=folder/"a.json",folder/"b.json"
            a.write_text(json.dumps(old),encoding="utf-8");b.write_text(json.dumps(new),encoding="utf-8")
            result=compare(old,new)
            for lang in ("en","zh"):
                for compact in (False,True):
                    chunks=list(iter_render(result,lang,changes_only=compact))
                    expected=render(result,lang,changes_only=compact).encode("utf-8")
                    self.assertEqual(b"".join(x.encode("utf-8") for x in chunks),expected)
                    count=sum(1 for row in result["files"] if not compact or row["status"]!="unchanged")
                    self.assertEqual(len(chunks),count+2)
                    h,j=folder/f"{lang}-{compact}.html",folder/f"{lang}-{compact}.json"
                    with redirect_stdout(io.StringIO()):
                        status=main(["compare",str(a),str(b),"--html",str(h),"--json",str(j),"--lang",lang]
                                    +(["--changes-only"] if compact else []))
                    self.assertEqual(status,1)
                    self.assertEqual(h.read_bytes(),expected)
                    self.assertEqual(json.loads(j.read_text(encoding="utf-8")),result)

    def test_late_render_failure_does_not_publish_either_output(self):
        from packreceipt.__main__ import main
        from contextlib import redirect_stderr
        import io
        def late_failure(*args,**kwargs):
            yield "already spooled"
            yield "\udcff"
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp);source=folder/"manifest.json"
            source.write_text(json.dumps(manifest([("file",b"x")])),encoding="utf-8")
            h,j=folder/"out.html",folder/"out.json"
            with patch("packreceipt.__main__.iter_render",late_failure),redirect_stderr(io.StringIO()):
                command=["compare",str(source),str(source),"--html",str(h),"--json",str(j)]
                self.assertEqual(main(command),2)
                self.assertFalse(h.exists());self.assertFalse(j.exists())
                h.write_bytes(b"old html");j.write_bytes(b"old json")
                self.assertEqual(main(command+["--force"]),2)
                self.assertEqual(h.read_bytes(),b"old html");self.assertEqual(j.read_bytes(),b"old json")
