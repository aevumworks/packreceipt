import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile

from examples.allocation_review import review
from packreceipt.core import ReceiptError


@unittest.skipUnless(sys.platform.startswith("linux"), "requires Linux st_blocks")
class AllocationReviewTests(unittest.TestCase):
    def test_limits_and_unavailable(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            path = root / "数据.bin"
            path.write_bytes(b"test")
            budget = [{"path": path.name, "max_allocated_bytes": path.stat().st_blocks * 512}]
            self.assertEqual(review(root, budget)["review_count"], 0)
            self.assertEqual(review(root, [{"path": "missing", "max_allocated_bytes": 0}])
                             ["files"][0]["status"], "missing")
            for bad in ([], budget+budget, [{"path": "../escape", "max_allocated_bytes": 0}],
                        [{"path": path.name, "max_allocated_bytes": True}]):
                with self.subTest(bad=bad), self.assertRaises(ReceiptError):
                    review(root, bad)
            (root/"link").symlink_to(path)
            with self.assertRaises(ReceiptError):
                review(root, [{"path": "link", "max_allocated_bytes": 0}])
            contract = root/"contract.json"
            contract.write_text('[{"path":"missing","path":"数据.bin","max_allocated_bytes":0}]', encoding="utf-8")
            proc = subprocess.run([sys.executable, "-m", "examples.allocation_review", root, contract],
                                  capture_output=True, timeout=15)
            self.assertEqual(proc.returncode, 2)

    @unittest.skipUnless(shutil.which("tar"), "requires GNU tar")
    def test_native_sparse_archive_comparison(self):
        tar_version = subprocess.check_output(["tar", "--version"], text=True)
        if "GNU tar" not in tar_version:
            self.skipTest("requires GNU tar sparse format")
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp).resolve()
            src, tar_dest, zip_dest = [base/name for name in ("source", "tar", "zip")]
            for folder in (src, tar_dest, zip_dest):
                folder.mkdir()
            path = src/"data.bin"
            with path.open("wb") as stream:
                stream.write(b"HEAD")
                stream.seek(8*1024*1024-4)
                stream.write(b"TAIL")
            budget = [{"path": "data.bin", "max_allocated_bytes": 128*1024}]
            if review(src, budget)["review_count"]:
                self.skipTest("filesystem does not report sparse allocation")
            manifest, contract = base/"manifest.json", base/"contract.json"
            contract.write_text(json.dumps(budget))

            def run(*args):
                return subprocess.run(args, capture_output=True, text=True, timeout=30)
            self.assertEqual(run(sys.executable, "-m", "packreceipt", "scan", src,
                                 "--out", manifest).returncode, 0)
            archive = base/"sample.tar"
            self.assertEqual(run("tar", "--sparse", "-cf", archive, "-C", src, "data.bin").returncode, 0)
            self.assertEqual(run("tar", "-xf", archive, "-C", tar_dest).returncode, 0)
            with zipfile.ZipFile(base/"sample.zip", "w", compression=zipfile.ZIP_DEFLATED) as z:
                z.write(path, "data.bin")
            with zipfile.ZipFile(base/"sample.zip") as z:
                z.extractall(zip_dest)
            if review(zip_dest, budget)["review_count"] == 0:
                self.skipTest("filesystem reports dense zero writes within budget")
            for folder, expected in ((tar_dest, 0), (zip_dest, 1)):
                self.assertEqual(hashlib.sha256((folder/"data.bin").read_bytes()).digest(),
                                 hashlib.sha256(path.read_bytes()).digest())
                proc = run(sys.executable, "-m", "packreceipt", "verify", manifest, folder,
                           "--html", base/(folder.name+".html"))
                self.assertEqual(proc.returncode, 0, proc.stderr)
                proc = run(sys.executable, "-m", "examples.allocation_review", folder, contract)
                self.assertEqual(proc.returncode, expected, proc.stderr)
                self.assertEqual(json.loads(proc.stdout)["files"][0]["logical_bytes"], 8*1024*1024)


if __name__ == "__main__":
    unittest.main()
