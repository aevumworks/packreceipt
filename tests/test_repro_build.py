import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
FILES = ("packreceipt-0.1.0.pyz", "packreceipt-0.1.0.zip", "SHA256SUMS.txt")


class ReproBuildTest(unittest.TestCase):
    def test_checkout_mtime_independent_and_app_runs(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            builds=[]
            for i, stamp in enumerate((1700000000,1760000000)):
                target=root/f"checkout-{i}"
                shutil.copytree(ROOT,target,ignore=shutil.ignore_patterns(".git","dist","__pycache__","*.pyc"))
                for path in target.rglob("*"):
                    if path.is_file():
                        os.utime(path,(stamp,stamp))
                subprocess.run([sys.executable,"scripts/build_release.py"],cwd=target,check=True,capture_output=True)
                builds.append(target/"dist")
            for name in FILES:
                self.assertEqual((builds[0]/name).read_bytes(),(builds[1]/name).read_bytes(),name)
            with zipfile.ZipFile(builds[0]/FILES[0]) as archive:
                self.assertIn("__main__.py",archive.namelist())
                self.assertIn("packreceipt/portability.py",archive.namelist())
                self.assertTrue(all(info.date_time==(1980,1,1,0,0,0) for info in archive.infolist()))
            source=root/"delivery";source.mkdir();(source/"note.txt").write_text("fixture",encoding="utf-8")
            receipt=root/"receipt.json"
            app=builds[0]/FILES[0]
            subprocess.run([sys.executable,str(app),"scan",str(source),"--out",str(receipt)],
                           check=True,capture_output=True)
            subprocess.run([sys.executable,str(app),"verify",str(receipt),str(source),"--html",str(root/"verify.html")],
                           check=True,capture_output=True)


if __name__=="__main__":
    unittest.main()
