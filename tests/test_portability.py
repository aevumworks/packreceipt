import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from packreceipt.core import ReceiptError
from packreceipt.portability import portability

ROOT = Path(__file__).resolve().parents[1]


def manifest(paths):
    return {"schema":"packreceipt.manifest.v1","algorithm":"sha256","label":"test",
            "files":[{"path":p,"size":0,"sha256":hashlib.sha256(b"").hexdigest()} for p in paths]}


class PortabilityTests(unittest.TestCase):
    def test_components_and_parent_aliases(self):
        paths=["Art/cover.svg","art/logo.svg","Draft","draft/notes.txt",
               "Café.svg","Cafe\u0301.svg","Straße.txt","STRASSE.txt","safe/unique.txt"]
        result=portability(manifest(paths))
        self.assertEqual(result["collision_groups"],4)
        by_kind={k:sum(x["kind"]==k for x in result["collisions"]) for k in
                 ("file_directory","directory_alias","file_alias")}
        self.assertEqual(by_kind,{"file_directory":1,"directory_alias":1,"file_alias":2})
        self.assertEqual(result,portability(manifest(reversed(paths))))

    def test_prefixes_not_repeated_and_not_compatibility_fold(self):
        self.assertEqual(portability(manifest(["A/x","A/y","B/x","ß.txt","x/ss.txt",
                                               "①.txt","1.txt"]))["collision_groups"],0)
        result=portability(manifest(["A/x","a/X","a/Y"]))
        self.assertEqual(result["collision_groups"],2)

    def test_invalid_manifest(self):
        for paths in (["a","a"],["a","a/x"]):
            with self.assertRaises(ReceiptError): portability(manifest(paths))

    def test_cli_read_only(self):
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/"manifest.json"
            path.write_text(json.dumps(manifest(["Art/x","art/y"])),encoding="utf-8")
            raw=path.read_bytes()
            cmd=[sys.executable,"-m","packreceipt","portability",str(path)]
            r=subprocess.run(cmd,cwd=ROOT,capture_output=True,text=True)
            self.assertEqual(r.returncode,1,r.stderr)
            self.assertEqual(json.loads(r.stdout)["collision_groups"],1)
            self.assertEqual(path.read_bytes(),raw)
            path.write_text(json.dumps(manifest(["Art/x","Art/y"])),encoding="utf-8")
            self.assertEqual(subprocess.run(cmd,cwd=ROOT,capture_output=True).returncode,0)
            path.write_text("wrong",encoding="utf-8")
            self.assertEqual(subprocess.run(cmd,cwd=ROOT,capture_output=True).returncode,2)


if __name__=="__main__":
    unittest.main()
