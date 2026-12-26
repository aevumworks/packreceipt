import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from examples.windows_name_review import review
from packreceipt.core import ReceiptError


def manifest(paths):
    return {"schema": "packreceipt.manifest.v1", "algorithm": "sha256",
            "label": "test", "files": [
                {"path": p, "size": 0, "sha256": hashlib.sha256(b"").hexdigest()}
                for p in paths]}


class WindowsNameReviewTests(unittest.TestCase):
    def test_component_rules_and_unique_parent(self):
        paths = ["NUL.txt", "Com¹/notes.txt", "Com¹/file", "LPT9.tar.gz",
                 "trail.", " leading", "nested/a:b", "bad?.txt", "tab\t.txt",
                 "safe/.hidden", "中文/图纸.pdf", "COM10.txt", "NULled.txt",
                 "room 2.txt", "①.txt", "space in/name.txt"]
        result = review(manifest(paths))
        expected = {"NUL.txt", "Com¹", "LPT9.tar.gz", "trail.", " leading",
                    "nested/a:b", "bad?.txt", "tab\t.txt"}
        self.assertEqual(result["review_count"], len(expected))
        self.assertEqual({r["path"] for r in result["findings"]}, expected)
        self.assertEqual(result, review(manifest(reversed(paths))))

    def test_console_device_stems_in_files_and_parent_directories(self):
        paths = ["CONIN$.txt", "conout$ .log", "nested/CONIN$ .dir/item.txt",
                 "nested/CONIN$ .dir/other.txt", "CONıN$.txt", "CONINX$.txt",
                 "conout$-notes.txt"]
        expected = {"CONIN$.txt", "conout$ .log", "nested/CONIN$ .dir", "CONıN$.txt"}
        result = review(manifest(paths))
        self.assertEqual(result["review_count"], len(expected))
        self.assertEqual({r["path"] for r in result["findings"]}, expected)
        self.assertTrue(all(r["reasons"] == ["device_name"] for r in result["findings"]))
        self.assertEqual(result, review(manifest(reversed(paths))))

    def test_no_alias_or_implicit_rename(self):
        self.assertEqual(review(manifest(["A/x", "a/y", ".temp"]))["review_count"], 0)
        with self.assertRaises(ReceiptError):
            review(manifest(["a", "a/x"]))

    def test_cli_read_only(self):
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "receipt.json"
            cmd = [sys.executable, "-m", "examples.windows_name_review", str(path)]
            for paths, code in [(["中文.pdf", "report.txt"], 0),
                                (["NUL.txt", "trailing "], 1)]:
                path.write_text(json.dumps(manifest(paths)), encoding="utf-8")
                before = path.read_bytes()
                result = subprocess.run(cmd, cwd=root, capture_output=True, text=True)
                self.assertEqual(result.returncode, code, result.stderr)
                self.assertEqual(json.loads(result.stdout)["review_count"], 2 * code)
                self.assertEqual(path.read_bytes(), before)
            path.write_text("not JSON", encoding="utf-8")
            self.assertEqual(subprocess.run(cmd, cwd=root, capture_output=True).returncode, 2)
