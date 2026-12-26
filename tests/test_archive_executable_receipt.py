"""Native Git archive mode-only difference, independently verified in both formats."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from packreceipt.core import scan
from examples.tar_manifest_review import compare as tar_compare
from examples.zip_manifest_review import compare as zip_compare

ROOT=Path(__file__).resolve().parents[1]


class ArchiveExecutableReceipt(unittest.TestCase):
    @unittest.skipUnless(shutil.which("git"),"requires native Git")
    def test_actual_git_mode_only_delivery(self):
        with TemporaryDirectory() as td:
            root=Path(td); repo=root/"repo"; repo.mkdir()
            approved=root/"approved"; approved.mkdir()
            data=b"#!/bin/sh\nprintf 'hello\\n'\n"
            (repo/"run.sh").write_bytes(data); (approved/"run.sh").write_bytes(data)
            manifest=scan(approved); receipt=root/"approved.json"
            receipt.write_text(json.dumps(manifest),encoding="utf-8")
            def git(*args):
                return subprocess.check_output(["git","-C",str(repo),*args],stderr=subprocess.PIPE)
            git("init","-q");git("config","core.autocrlf","false")
            git("config","tar.umask","0002");git("add","run.sh")
            def commit(mode):
                git("update-index","--chmod="+mode,"run.sh")
                git("-c","user.name=Fixture","-c","user.email=fixture@example.invalid","commit","-qm",mode)
                return git("rev-parse","HEAD").decode().strip()
            good=commit("+x"); bad=commit("-x")
            self.assertEqual(git("show",good+":run.sh"),git("show",bad+":run.sh"))
            for ext,fmt,compare in (("zip","zip",zip_compare),("tar.gz","tar.gz",tar_compare)):
                for rev,expected in ((good,0),(bad,1)):
                    path=root/(rev+"."+ext)
                    path.write_bytes(git("archive","--format="+fmt,"--prefix=delivery/",rev))
                    before=path.read_bytes()
                    if ext=="zip":
                        with ZipFile(path) as z:
                            self.assertEqual(z.read("delivery/run.sh"),data)
                            mode=z.getinfo("delivery/run.sh").external_attr>>16
                    else:
                        with tarfile.open(path,"r:gz") as t:
                            self.assertEqual(t.extractfile("delivery/run.sh").read(),data)
                            mode=t.getmember("delivery/run.sh").mode
                    self.assertEqual(bool(mode&0o100),not expected)
                    self.assertTrue(compare(manifest,path,strip_prefix="delivery")["matched"])
                    module="examples."+("zip" if ext=="zip" else "tar")+"_manifest_review"
                    cmd=[sys.executable,"-m",module,str(receipt),str(path),"--strip-prefix","delivery","--require-executable","run.sh"]
                    r=subprocess.run(cmd,cwd=ROOT,capture_output=True)
                    self.assertEqual(r.returncode,expected,r.stderr)
                    report=json.loads(r.stdout)
                    self.assertEqual(report["issues"],[{"path":"run.sh","status":"executable_metadata_missing"}] if expected else [])
                    self.assertEqual(report["members_hashed"],1)
                    self.assertEqual(report["required_executables"],1)
                    self.assertEqual(path.read_bytes(),before)
                    r=subprocess.run(cmd+["--require-executable","missing.sh"],cwd=ROOT,capture_output=True)
                    self.assertEqual(r.returncode,2,r.stderr)


if __name__=="__main__":unittest.main()
