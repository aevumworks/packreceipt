import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from examples.wheel_dependency_replay import APPROVED,wheel,replay
from packreceipt.wheel_dependency_review import metadata,decode_contract

ROOT=Path(__file__).resolve().parents[1]


class DependencyReceiptTests(unittest.TestCase):
    def test_literal_declarations_and_malformed(self):
        raw=b"Metadata-Version: 2.4\r\nRequires-Dist: pkg==1\r\nRequires-Dist: pkg==1\r\n\r\nRequires-Dist: ignored\n"
        self.assertEqual(metadata(raw),{"requires_python":None,"requires_dist":["pkg==1"]*2,"provides_extra":[]})
        for raw in (b"Requires-Python: >=3\nRequires-Python: >=4\n",b"Requires-Dist: pkg\n continued\n",
                    b"Requires-Dist: \n",b"Requires-Dist: p\x00kg\n",b"Requires-Dist: x\ry\n"):
            with self.assertRaises(ValueError):metadata(raw)
        for raw in (b'{"requires_python":null,"requires_python":null,"requires_dist":[],"provides_extra":[]}',
                    b'{"requires_python":null,"requires_dist":[true],"provides_extra":[]}',b'{}'):
            with self.assertRaises(ValueError):decode_contract(raw)

    def test_compile_independently_pinned_wheel(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            fixture=wheel(root,"packreceipt_demo_app","1.0","Requires-Python: >=3.10\nRequires-Dist: packreceipt_demo_dep==1.0\nProvides-Extra: demo\n")
            source=fixture.read_bytes();pin=hashlib.sha256(source).hexdigest()
            out=root/"contract.json";cmd=[sys.executable,"-S","-B","-m","packreceipt","wheel-dependency-contract",str(fixture),"--require-approved-sha256",pin,"--out",str(out)]
            result=subprocess.run(cmd,cwd=ROOT,capture_output=True,timeout=20)
            self.assertEqual(result.returncode,0,result.stderr)
            report=json.loads(result.stdout);contract=out.read_bytes()
            self.assertEqual(json.loads(contract),APPROVED)
            self.assertEqual(report["approved_wheel_sha256"],pin)
            self.assertEqual(report["contract_sha256"],hashlib.sha256(contract).hexdigest())
            self.assertEqual(subprocess.run(cmd,cwd=ROOT,capture_output=True,timeout=20).returncode,2)
            self.assertEqual(out.read_bytes(),contract);self.assertEqual(fixture.read_bytes(),source)
            bad=root/"unavailable.json";cmd[-1]=str(bad);cmd[cmd.index(pin)]="0"*64
            self.assertEqual(subprocess.run(cmd,cwd=ROOT,capture_output=True,timeout=20).returncode,2)
            self.assertFalse(bad.exists())
            cmd[cmd.index("0"*64)]=pin;cmd[-1]=str(fixture)
            self.assertEqual(subprocess.run(cmd,cwd=ROOT,capture_output=True,timeout=20).returncode,2)
            self.assertEqual(fixture.read_bytes(),source)
            import zipfile
            corrupt_dir=root/"corrupt";corrupt_dir.mkdir()
            corrupt=corrupt_dir/fixture.name
            with zipfile.ZipFile(fixture) as src,zipfile.ZipFile(corrupt,"w") as dst:
                for name in src.namelist():
                    data=src.read(name)
                    if name.endswith(".dist-info/METADATA"):data+=b"Requires-Dist: surprise\n"
                    dst.writestr(name,data)
            # A correctly pinned byte sequence is not enough if RECORD
            # is internally inconsistent.
            cmd[cmd.index(str(fixture))]=str(corrupt)
            cmd[cmd.index(pin)]=hashlib.sha256(corrupt.read_bytes()).hexdigest()
            cmd[-1]=str(bad)
            self.assertEqual(subprocess.run(cmd,cwd=ROOT,capture_output=True,timeout=20).returncode,2)
            self.assertFalse(bad.exists())

    @unittest.skipUnless(importlib.util.find_spec('pip'), 'optional native pip required')
    def test_native_pip_plan_and_exact_cli(self):
        r=replay()
        self.assertEqual(len(r["cases"]),7)
        self.assertEqual(sum(c["dependency_contract_matches"] for c in r["cases"].values()),2)
        with TemporaryDirectory() as tmp:
            root=Path(tmp);f=root/"fixture";f.mkdir()
            path=wheel(f,"packreceipt_demo_app","1.0","Requires-Python: >=3.10\nRequires-Dist: packreceipt_demo_dep==1.0\nProvides-Extra: demo\n")
            contract=root/"contract.json";contract.write_text(json.dumps(APPROVED),encoding="utf8")
            pin=hashlib.sha256(contract.read_bytes()).hexdigest()
            cmd=[sys.executable,"-S","-B","-m","packreceipt","wheel-review",str(path),"--dependency-contract",str(contract)]
            for suffix,status in [([],0),(["--require-dependency-contract-sha256",pin],0),(["--require-dependency-contract-sha256","0"*64],2)]:
                p=subprocess.run(cmd+suffix,cwd=ROOT,capture_output=True,timeout=20)
                self.assertEqual(p.returncode,status,p.stderr)
                if status==0:self.assertTrue(json.loads(p.stdout)["checks"]["dependencies"]["matched"])
                else:self.assertEqual(p.stdout,b"")
