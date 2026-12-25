import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile

from examples.file_identity_review import review
from packreceipt.core import ReceiptError


@unittest.skipUnless(os.name == "posix", "requires POSIX file identity")
class FileIdentityReviewTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name).resolve()
        self.root = self.base / "source"
        self.root.mkdir()
        (self.root / "master.txt").write_text("approved revision\n")
        try:
            os.link(self.root / "master.txt", self.root / "copy.txt")
        except OSError as exc:
            self.skipTest(f"filesystem does not support hard links: {exc}")
        (self.root / "independent.txt").write_text("approved revision\n")
        self.contract = [
            {"paths": ["master.txt", "copy.txt"], "relation": "same"},
            {"paths": ["master.txt", "independent.txt"], "relation": "distinct"},
        ]

    def test_declared_pairs_and_bad_inputs(self):
        self.assertEqual(review(self.root, self.contract)["review_count"], 0)
        flipped = [{"paths": ["master.txt", "copy.txt"], "relation": "distinct"}]
        self.assertEqual(review(self.root, flipped)["review_count"], 1)
        missing = [{"paths": ["missing.txt", "copy.txt"], "relation": "distinct"}]
        self.assertEqual(review(self.root, missing)["pairs"][0]["actual"], "missing")
        with self.assertRaises(ReceiptError):
            review(self.root, [{"paths": ["../escape", "copy.txt"], "relation": "same"}])
        with self.assertRaises(ReceiptError):
            review(self.root, self.contract + [self.contract[0]])
        (self.root / "symbolic.txt").symlink_to("master.txt")
        with self.assertRaises(ReceiptError):
            review(self.root, [{"paths": ["symbolic.txt", "copy.txt"], "relation": "same"}])

    @unittest.skipUnless(shutil.which("tar"), "requires tar")
    def test_real_archive_and_byte_receipt(self):
        def run(*args):
            return subprocess.run(args, capture_output=True, text=True, check=True)
        manifest = self.base / "manifest.json"
        run(sys.executable, "-m", "packreceipt", "scan", str(self.root), "--out", str(manifest))
        tar = self.base / "sample.tar"
        zip_path = self.base / "sample.zip"
        names = ["master.txt", "copy.txt", "independent.txt"]
        run("tar", "-cf", str(tar), "-C", str(self.root), *names)
        with zipfile.ZipFile(zip_path, "w") as archive:
            for name in names:
                archive.write(self.root / name, name)
        for kind, expect_same in (("tar", True), ("zip", False)):
            dest = self.base / kind
            dest.mkdir()
            if kind == "tar":
                run("tar", "-xf", str(tar), "-C", str(dest))
            else:
                # This archive is created above from the three known ordinary files.
                with zipfile.ZipFile(zip_path) as archive:
                    archive.extractall(dest)
            run(sys.executable, "-m", "packreceipt", "verify", str(manifest),
                str(dest), "--html", str(self.base / (kind + ".html")))
            result = review(dest, self.contract)
            self.assertEqual(result["review_count"], int(not expect_same))
            self.assertEqual(os.path.samefile(dest / "master.txt", dest / "copy.txt"), expect_same)
            (dest / "master.txt").write_text("edited revision\n")
            self.assertEqual((dest / "copy.txt").read_text() == "edited revision\n", expect_same)
            self.assertEqual((dest / "independent.txt").read_text(), "approved revision\n")

    def test_cli_return_codes(self):
        contract = self.base / "pairs.json"
        contract.write_text(json.dumps(self.contract))
        args = [sys.executable, "-m", "examples.file_identity_review", str(self.root), str(contract)]
        self.assertEqual(subprocess.run(args, capture_output=True).returncode, 0)
        (self.root / "copy.txt").unlink()
        self.assertEqual(subprocess.run(args, capture_output=True).returncode, 1)
        contract.write_text("[]")
        self.assertEqual(subprocess.run(args, capture_output=True).returncode, 2)


if __name__ == "__main__":
    unittest.main()
