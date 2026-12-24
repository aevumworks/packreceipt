import os
from pathlib import Path
import stat
import tempfile
import unittest
import zipfile

from examples.executable_review import review
from packreceipt.core import ReceiptError, scan, compare


@unittest.skipUnless(os.name == "posix", "POSIX mode bits only")
class ExecutableReviewTests(unittest.TestCase):
    def test_byte_receipt_passes_but_zip_extraction_loses_execute_bit(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            approved = root / "approved"
            approved.mkdir()
            file = approved / "launch"
            file.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            file.chmod(0o755)
            z = root / "bundle.zip"
            with zipfile.ZipFile(z, "w") as archive:
                archive.write(file, "launch")
            extracted = root / "extracted"
            with zipfile.ZipFile(z) as archive:
                archive.extractall(extracted)
            self.assertEqual(compare(scan(approved),scan(extracted))["counts"]["unchanged"],1)
            self.assertEqual(review(approved,["launch"])["review_count"],0)
            self.assertEqual(review(extracted,["launch"])["files"][0]["status"],
                             "missing_owner_execute_bit")
            self.assertEqual(stat.S_IMODE(file.stat().st_mode),0o755)

    def test_missing_and_non_owner_exec_are_distinct(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            p = root / "launch"
            p.write_text("not run")
            p.chmod(0o655)
            result=review(root,["launch","missing"])
            self.assertEqual([r["status"] for r in result["files"]],
                             ["missing_owner_execute_bit","missing"])

    def test_refuses_links_and_invalid_paths(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            (root/"folder").mkdir()
            (root/"outside").write_text("not run")
            (root/"alias").symlink_to(root/"folder",target_is_directory=True)
            for paths in (["alias/anything"],["../outside"],["outside","outside"],[],["folder"]):
                with self.subTest(paths=paths),self.assertRaises(ReceiptError):
                    review(root,paths)


if __name__ == "__main__":
    unittest.main()
