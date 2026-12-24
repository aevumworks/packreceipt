import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from packreceipt.core import SCHEMA, compare
from packreceipt.report import render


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
