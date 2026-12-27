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
