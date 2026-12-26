"""Independent synthetic controls for strict unsigned SHA-256 wheel RECORD."""
import base64
import csv
import hashlib
import io
import unittest
from zipfile import ZipFile

from scripts.wheel_record import review


class WheelRecordTest(unittest.TestCase):
    def test_exact_record_coverage_and_bytes(self):
        member = "fixture/data.txt"
        record = "fixture-0.0.1.dist-info/RECORD"
        payload = b"controlled fixture"
        digest = "sha256=" + base64.urlsafe_b64encode(hashlib.sha256(payload).digest()).decode().rstrip("=")
        good = [member, digest, str(len(payload))]
        self_row = [record, "", ""]
        cases = [
            ([good, self_row], None),
            ([self_row], "not_in_record"),
            ([good, good, self_row], "duplicate_record"),
            ([[member, "sha256=bad", good[2]], self_row], "wrong_or_unsupported_hash"),
            ([[member, digest, "0"], self_row], "wrong_size"),
            ([good, [record, digest, "0"]], "invalid_self_record"),
            ([good, self_row, ["absent", digest, "0"]], "not_in_archive"),
        ]
        for rows, status in cases:
            with self.subTest(status=status):
                text = io.StringIO(newline="")
                csv.writer(text).writerows(rows)
                binary = io.BytesIO()
                with ZipFile(binary, "w") as archive:
                    archive.writestr(member, payload)
                    archive.writestr(record, text.getvalue())
                raw = binary.getvalue()
                with ZipFile(binary) as archive:
                    self.assertIsNone(archive.testzip())
                    result = review(archive)
                self.assertEqual(result["matched"], status is None)
                self.assertEqual([a["status"] for a in result["issues"]], [] if status is None else [status])
                self.assertEqual(binary.getvalue(), raw)


if __name__ == "__main__":
    unittest.main()
