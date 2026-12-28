import hashlib,json,subprocess,sys,tempfile,unittest
from pathlib import Path
from packreceipt.import_origin_review import review,resolve

class ImportOriginTests(unittest.TestCase):
    def test_native_order_shadow_and_no_execution(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);early=p/"early";late=p/"late";early.mkdir();late.mkdir()
            pkg=late/"receipt_fixture";pkg.mkdir()
            code=b"raise RuntimeError('must not execute')\n"
            (pkg/"__init__.py").write_bytes(code)
            c=p/"contract.json";c.write_text(json.dumps({"module":"receipt_fixture","root_index":1,"path":"receipt_fixture/__init__.py","sha256":hashlib.sha256(code).hexdigest()}))
            pin=hashlib.sha256(c.read_bytes()).hexdigest()
            self.assertTrue(review(c,pin,[early,late])["matched"])
            (early/"receipt_fixture.py").write_bytes(code) # identical bytes, wrong binding
            result=review(c,pin,[early,late]);self.assertFalse(result["matched"]);self.assertEqual(result["observed"]["root_index"],0)
            cmd=[sys.executable,"-S","-B","-m","packreceipt","import-origin-review",str(c),"--require-contract-sha256",pin,"--root",str(early),"--root",str(late)]
            self.assertEqual(subprocess.run(cmd,capture_output=True).returncode,1)
            (early/"receipt_fixture.py").unlink()
            (early/"receipt_fixture").mkdir() # namespace portion not concrete
            self.assertTrue(review(c,pin,[early,late])["matched"])
            self.assertEqual(subprocess.run(cmd,capture_output=True).returncode,0)
            self.assertEqual(subprocess.run([*cmd,"--root",str(late)],capture_output=True).returncode,2)
            with self.assertRaises(ValueError):review(c,"0"*64,[early,late])
    def test_unsupported_and_links(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)
            self.assertIsNone(resolve("missing",[p]))
            (p/"fixture.pyc").write_bytes(b"not executable")
            with self.assertRaises(ValueError):resolve("fixture",[p])
            with self.assertRaises(ValueError):resolve("pkg.sub",[p])
            try:(p/"linked.py").symlink_to("missing.py")
            except OSError:return
            # Broken symlinks cannot be resolved as actual module. Existing
            # symlink must be rejected rather than read target bytes.
            (p/"real.py").write_text("VALUE=1")
            (p/"linked.py").unlink();(p/"linked.py").symlink_to("real.py")
            with self.assertRaises(ValueError):resolve("linked",[p])
