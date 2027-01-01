import hashlib,json,subprocess,sys
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest,zipfile
from packreceipt.zipapp_name_receipt import mapping,review
def digest(x):return hashlib.sha256(x).hexdigest()
class ZipAppNameTest(unittest.TestCase):
    def test_plan_and_receipt(self):
        rows=[{"name":"app.v1","main_sha256":digest(b"1")},{"name":"app.v2","main_sha256":digest(b"2")}]
        self.assertEqual(mapping(rows)["native_default_collisions"],{"app.pyz":["app.v1.pyz","app.v2.pyz"]})
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            with zipfile.ZipFile(root/"app.v1.pyz","w") as z:z.writestr("__main__.py",b"2")
            self.assertEqual([r["status"] for r in review(rows,root)["results"]],["differs","missing"])
            with zipfile.ZipFile(root/"app.v2.pyz","w") as z:z.writestr("__main__.py",b"2")
            (root/"app.v1.pyz").write_bytes(b"not zip")
            self.assertEqual([r["status"] for r in review(rows,root)["results"]],["unverified","match"])
            with zipfile.ZipFile(root/"app.v1.pyz","w") as z:z.writestr("__main__.py",b"1")
            self.assertTrue(review(rows,root)["matched"])
        for name in ("../x","X/1","x\\y","x\0","x\n"):
            with self.assertRaises(ValueError):mapping([{"name":name,"main_sha256":"0"*64}])
        with self.assertRaises(ValueError):mapping([{"name":"Foo","main_sha256":"0"*64},{"name":"foo","main_sha256":"1"*64}])
    def test_cli_and_pin(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp);a=root/"plan.json"
            a.write_text(json.dumps([{"name":"version.1","main_sha256":digest(b"1")}]))
            pin=digest(a.read_bytes());cmd=[sys.executable,"-S","-B","-m","packreceipt.zipapp_name_receipt",str(a),"--require-plan-sha256"]
            self.assertEqual(subprocess.run(cmd+[pin],capture_output=True).returncode,0)
            self.assertEqual(subprocess.run(cmd+[pin,str(root)],capture_output=True).returncode,1)
            standard=[sys.executable,"-S","-B","-m","packreceipt.zipapp_name_receipt",str(a),str(root),"--require-plan-sha256",pin]
            self.assertEqual(subprocess.run(standard,capture_output=True).returncode,1)
            self.assertEqual(subprocess.run(cmd+["0"*64],capture_output=True).returncode,2)
