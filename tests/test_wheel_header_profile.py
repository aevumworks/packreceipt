import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from packreceipt.wheel_header_profile import header_profile,inspect
from examples.wheel_header_profile_replay import wheel
class HeaderProfileTests(unittest.TestCase):
    def test_body_ignored_and_exact_source(self):
        self.assertTrue(header_profile(b"Name: demo\n\nbody  \n")["profile_match"])
        r=header_profile(b"Name: demo \r\nSummary: example\t\r\n\r\nbody  ")
        self.assertEqual(r["trailing_horizontal_space"],[{"line":1,"field":"name","trailing_bytes":1},{"line":2,"field":"summary","trailing_bytes":1}])
        with self.assertRaises(ValueError):header_profile(b"Name: demo\n folded\n")
    def test_record_valid_but_profile_fails(self):
        with TemporaryDirectory() as d:
            f=Path(d)/"demo-1.0-py3-none-any.whl"
            for suffix in (b"",b" "):
                wheel(f,b"Metadata-Version: 2.5\nName: demo"+suffix+b"\nVersion: 1.0\n\nbody  \n")
                before=f.read_bytes();r=inspect(f)
                self.assertTrue(r["record_matches"]);self.assertEqual(r["profile_match"],not suffix)
                self.assertEqual(f.read_bytes(),before)
    def test_cli_profile_and_source_unchanged(self):
        import subprocess,sys,json
        with TemporaryDirectory() as d:
            f=Path(d)/"demo-1.0-py3-none-any.whl"
            for suffix,code in ((b"",0),(b" ",1)):
                wheel(f,b"Metadata-Version: 2.5\nName: demo"+suffix+b"\nVersion: 1.0\n\nbody  \n")
                before=f.read_bytes()
                r=subprocess.run([sys.executable,"-S","-B","-m","packreceipt.wheel_header_profile",str(f)],capture_output=True)
                self.assertEqual(r.returncode,code,r.stderr)
                self.assertEqual(json.loads(r.stdout)["profile_match"],not suffix)
                self.assertEqual(f.read_bytes(),before)
