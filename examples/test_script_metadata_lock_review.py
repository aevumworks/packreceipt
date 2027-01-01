import codecs,hashlib,unittest
from script_metadata_lock_review import review,script_metadata

SRC=b'# /// script\n# requires-python = ">=3.11,<3.13"\n# dependencies = []\n# ///\nprint(1)\n'
LOCK=b'requires-python = ">=3.11, <3.13"\n'

class TestReceipt(unittest.TestCase):
    def test_bom(self):
        for raw in (SRC,codecs.BOM_UTF8+SRC,codecs.BOM_UTF8+b'\r\n'+SRC.replace(b'\n',b'\r\n')):
            r=review(raw,LOCK,hashlib.sha256(raw).hexdigest());self.assertTrue(r['matched'])
            self.assertFalse(review(raw,b'requires-python = ">=3.12"',hashlib.sha256(raw).hexdigest())['matched'])
    def test_invalid(self):
        for raw in (b'',SRC+SRC,b'# /// script\n# requires-python="bad"\n# ///',SRC.replace(b'# ///\n',b'print(2)\n')):
            with self.subTest(raw=raw),self.assertRaises(ValueError):script_metadata(raw)
    def test_pin(self):
        with self.assertRaises(ValueError):review(SRC,LOCK,'0'*64)
    def test_dependency_roster(self):
        raw=SRC.replace(b'dependencies = []',b'dependencies = ["Calibration_Probe==1.0"]')
        h=hashlib.sha256(raw).hexdigest()
        self.assertFalse(review(raw,LOCK,h)['matched'])
        self.assertTrue(review(raw,LOCK+b'\n[manifest]\nrequirements=[{name="calibration-probe",specifier="==1.0"}]\n',h)['matched'])
    def test_cli(self):
        import pathlib,subprocess,sys,tempfile,json
        with tempfile.TemporaryDirectory() as d:
            a=pathlib.Path(d)/'a.py'; b=pathlib.Path(d)/'a.py.lock';a.write_bytes(SRC);pin=hashlib.sha256(SRC).hexdigest();
            for raw,expected in ((LOCK,0),(b'requires-python=">=3.12"',1),(b'invalid',2)):
                b.write_bytes(raw);r=subprocess.run([sys.executable,'-S','-B','script_metadata_lock_review.py',str(a),str(b),'--source-sha256',pin],capture_output=True)
                self.assertEqual(r.returncode,expected,r.stderr);self.assertEqual(a.read_bytes(),SRC);self.assertEqual(b.read_bytes(),raw)
