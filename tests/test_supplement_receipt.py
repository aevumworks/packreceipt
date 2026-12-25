"""Real temporary files, independent frozen first receipt and approved hashes."""
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import subprocess
import sys

from packreceipt.core import scan, ReceiptError
from examples.supplement_receipt import audit


def digest(b):
    return hashlib.sha256(b).hexdigest()


def save(path, value):
    path.write_text(json.dumps(value), encoding="utf-8")


class SupplementReceiptTest(unittest.TestCase):
    def test_equal_count_different_membership_and_bytes(self):
        with TemporaryDirectory() as td:
            root = Path(td)
            first, sup = root / "first", root / "supplement"
            first.mkdir()
            sup.mkdir()
            for name, content in (("A101.txt", b"A101 R1"), ("A102.txt", b"A102 R1"),
                                  ("E001.txt", b"E001 R1")):
                (first / name).write_bytes(content)
            receipt = root / "first.json"
            save(receipt, scan(first))
            bound = digest(receipt.read_bytes())
            approved, observed = root / "approved.json", root / "observed.json"
            common = dict(scope="fictional-job-17", first_receipt_sha256=bound)
            # Independent prior expectation, not derived from staged supplement.
            save(approved, {**common, "rows": [
                dict(id="A101", revision="r2", sha256=digest(b"A101 R2")),
                dict(id="E001", revision="r2", sha256=digest(b"E001 R2")),
            ]})
            (sup / "one.txt").write_bytes(b"A101 R2")
            (sup / "two.txt").write_bytes(b"E001 R2")
            original = [(first / x).read_bytes() for x in ("A101.txt", "A102.txt", "E001.txt")]
            rows = [dict(id="A101", revision="r2", path="one.txt"),
                    dict(id="E001", revision="r2", path="two.txt")]
            def run(records=rows):
                save(observed, {**common, "rows": records})
                result = audit(receipt, first, approved, observed, sup)
                self.assertEqual((result["approved_rows"], result["observed_rows"],
                                  result["supplement_files"]), (2, 2, 2))
                return result
            self.assertTrue(run()["matches"])
            cmd = [sys.executable, "-m", "examples.supplement_receipt",
                   str(receipt), str(first), str(approved), str(observed), str(sup)]
            completed = subprocess.run(cmd, text=True, capture_output=True)
            self.assertEqual(completed.returncode, 0, completed.stderr)
            self.assertTrue(json.loads(completed.stdout)["matches"])
            wrong = run([{**rows[0], "id": "A102"}, rows[1]])
            self.assertEqual((wrong["missing_ids"], wrong["unexpected_ids"]), (["A101"], ["A102"]))
            self.assertFalse(wrong["matches"])
            completed = subprocess.run(cmd, text=True, capture_output=True)
            self.assertEqual(completed.returncode, 1, completed.stderr)
            self.assertFalse(json.loads(completed.stdout)["matches"])
            stale = run([{**rows[0], "revision": "r1"}, rows[1]])
            self.assertEqual(stale["wrong_revision_ids"], ["A101"])
            self.assertFalse(stale["matches"])
            (sup / "one.txt").write_bytes(b"A101 R1")
            wrong_bytes = run()
            self.assertEqual(wrong_bytes["wrong_bytes_ids"], ["A101"])
            self.assertEqual(wrong_bytes["wrong_revision_ids"], [])
            self.assertFalse(wrong_bytes["matches"])
            (sup / "one.txt").write_bytes(b"A101 R2")
            duplicate = run([rows[0], {**rows[1], "id": "A101"}])
            self.assertEqual(duplicate["duplicate_ids"], ["A101"])
            self.assertEqual(duplicate["missing_ids"], ["E001"])
            self.assertFalse(duplicate["matches"])
            self.assertEqual([(first / x).read_bytes() for x in
                              ("A101.txt", "A102.txt", "E001.txt")], original)
            (first / "A101.txt").write_bytes(b"A101 R2")
            altered = run()
            self.assertFalse(altered["first_matches"])
            self.assertFalse(altered["matches"])
            self.assertEqual(altered["first_counts"]["modified"], 1)
            self.assertEqual(altered["wrong_bytes_ids"], [])
            (first / "A101.txt").write_bytes(original[0])
            self.assertTrue(run()["matches"])
            (sup / "two.txt").rename(sup / "unexpected.txt")
            unlisted = run()
            self.assertEqual(unlisted["missing_files"], ["two.txt"])
            self.assertEqual(unlisted["unlisted_files"], ["unexpected.txt"])
            self.assertFalse(unlisted["matches"])
            save(observed, {**common, "scope": "unrelated", "rows": rows})
            with self.assertRaises(ReceiptError):
                audit(receipt, first, approved, observed, sup)
            completed = subprocess.run(cmd, text=True, capture_output=True)
            self.assertEqual(completed.returncode, 2, completed.stderr)
            self.assertEqual(completed.stdout, "")
            with self.assertRaises(ReceiptError):
                audit(receipt, first, approved, observed, first)
            save(observed, {**common, "first_receipt_sha256": "0"*64, "rows": rows})
            with self.assertRaises(ReceiptError):
                audit(receipt, first, approved, observed, sup)
