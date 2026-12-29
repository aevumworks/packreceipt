import json,hashlib,subprocess,sys,tempfile,unittest
from pathlib import Path
from examples.wheel_tag_replay import write_variant
from packreceipt.wheel_command_review import review
ROOT=Path(__file__).resolve().parents[1]
class WheelCommandTests(unittest.TestCase):
    def test_launcher_and_module_declarations(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);p=root/"fixture-1.0-py3-none-any.whl";rec="fixture-1.0.dist-info/RECORD"
            meta="fixture-1.0.dist-info/entry_points.txt";base={rec:b"","fixture/__init__.py":b"# approved"}
            cases=[
                ({meta:b"[console_scripts]\nfixture=fixture:main\n"},"console","declared"),
                ({meta:b"[console_scripts]\nFixture=fixture:main\n"},"console","ambiguous_or_case_different"),
                ({meta:b"[gui_scripts]\nfixture=fixture:main\n"},"console","ambiguous_or_case_different"),
                ({meta:b"[console_scripts]\nfixture=fixture:main\n","fixture-1.0.data/scripts/fixture":b"# raw"},"console","ambiguous_or_case_different"),
                ({"fixture-1.0.data/scripts/fixture":b"# raw"},"console","declared"),
                ({},"console","not_declared"),
                ({"fixture/__main__.py":b"# approved"},"python-module","declared"),
                ({"fixture-1.0.data/purelib/fixture/__main__.py":b"# approved"},"python-module","declared"),
                ({"fixture/__main__.py":b"# approved","fixture.py":b"# shadow"},"python-module","ambiguous_or_case_different"),
                ({},"python-module","not_declared"),
            ]
            for files,kind,status in cases:
                with self.subTest(kind=kind,status=status):
                    write_variant(p,{**base,**files},rec)
                    raw=p.read_bytes();pin=hashlib.sha256(raw).hexdigest()
                    result=review(p,kind,"fixture",pin)
                    self.assertEqual(result["launcher_status"],status)
                    self.assertEqual(result["matched"],status=="declared")
                    self.assertTrue(result["record_matches"])
                    self.assertEqual(raw,p.read_bytes())
            with self.assertRaises(ValueError):review(p,"console","fixture","0"*64)
    def test_source_cli_exit(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"fixture-1.0-py3-none-any.whl";rec="fixture-1.0.dist-info/RECORD"
            write_variant(p,{rec:b"","fixture/__main__.py":b"# approved"},rec)
            pin=hashlib.sha256(p.read_bytes()).hexdigest()
            for kind,h,code in (("python-module",pin,0),("console",pin,1),("python-module","0"*64,2)):
                proc=subprocess.run([sys.executable,"-S","-B","-m","packreceipt","wheel-command-review",str(p),"--kind",kind,"--name","fixture","--require-wheel-sha256",h],cwd=ROOT,capture_output=True)
                self.assertEqual(proc.returncode,code,proc.stderr)
                if code!=2:self.assertEqual(json.loads(proc.stdout)["matched"],code==0)
