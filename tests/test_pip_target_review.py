import hashlib
import importlib.metadata
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from examples.wheel_tag_replay import write_variant
from packreceipt import __version__
from packreceipt.pip_target_review import review


ROOT=Path(__file__).resolve().parents[1]


class PipTargetReview(unittest.TestCase):
    def test_full_set_and_packaging(self):
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp).resolve()
            wheelhouse=base/"wheels";wheelhouse.mkdir()
            target=base/"target";target.mkdir()
            expected={}
            for package in ("alpha","beta"):
                wheel=wheelhouse/f"{package}-1.0-py3-none-any.whl"
                dist=f"{package}-1.0.dist-info"
                record=dist+"/RECORD"
                members={f"shared/{package}.py":b"VALUE = 1\n",
                         dist+"/METADATA":f"Metadata-Version: 2.1\nName: {package}\nVersion: 1.0\n".encode(),
                         dist+"/WHEEL":b"Wheel-Version: 1.0\nRoot-Is-Purelib: true\nTag: py3-none-any\n",
                         record:b""}
                write_variant(wheel,members,record)
                expected[package]={"version":"1.0","sha256":hashlib.sha256(wheel.read_bytes()).hexdigest()}
                for n,data in members.items():
                    p=target/n;p.parent.mkdir(exist_ok=True);p.write_bytes(data)
            contract=base/"approved.json";contract.write_text(json.dumps(expected),encoding="utf8")
            pin=hashlib.sha256(contract.read_bytes()).hexdigest()
            args=["pip-target-review",str(contract),str(wheelhouse),str(target),"--require-contract-sha256"]
            source=([sys.executable,"-S","-B","-m","packreceipt"],ROOT)
            dist=base/"dist"
            subprocess.run([sys.executable,"scripts/build_release.py","--out-dir",str(dist)],
                           cwd=ROOT,check=True,capture_output=True,timeout=120)
            portable=([sys.executable,"-I","-S","-B",str(dist/f"packreceipt-{__version__}.pyz")],base)
            prefixes=[source,portable]
            try:
                tooling=int(importlib.metadata.version("setuptools").split(".")[0])>=77
                importlib.metadata.version("wheel")
            except importlib.metadata.PackageNotFoundError:
                tooling=False
            if tooling:
                wheels=base/"release";wheels.mkdir()
                subprocess.run([sys.executable,"scripts/build_wheel.py","--out-dir",str(wheels)],
                               cwd=ROOT,check=True,capture_output=True,timeout=120)
                archive,=wheels.glob("*.whl")
                installed=base/"installed"
                subprocess.run([sys.executable,"-m","pip","install","--no-index","--no-deps",
                                "--target",str(installed),str(archive)],cwd=base,check=True,
                               capture_output=True,timeout=120)
                prefixes.append(([sys.executable,"-I","-S","-B","-c",
                    "import sys; sys.path.insert(0,sys.argv.pop(1)); from packreceipt.__main__ import main; raise SystemExit(main())",
                    str(installed)],base))
            def check(code,p=pin):
                outputs=[]
                for prefix,cwd in prefixes:
                    proc=subprocess.run(prefix+args+[p],cwd=cwd,capture_output=True,timeout=30)
                    self.assertEqual(proc.returncode,code,proc.stderr)
                    outputs.append((proc.stdout,proc.stderr))
                self.assertTrue(all(x==outputs[0] for x in outputs))
                return json.loads(outputs[0][0]) if code!=2 else None
            self.assertTrue(check(0)["metadata_roster_matches"])
            (target/"shared/beta.py").unlink()
            missing=check(1)
            self.assertTrue(missing["metadata_roster_matches"])
            self.assertEqual([r["matched"] for r in missing["wheels"]],[True,False])
            (target/"shared/beta.py").write_bytes(b"VALUE = 1\n")
            extra=target/"unexpected-1.0.dist-info";extra.mkdir()
            (extra/"METADATA").write_text("Name: unexpected\nVersion: 1.0\n",encoding="utf8")
            self.assertFalse(check(1)["metadata_roster_matches"])
            check(2,"0"*64)
            (wheelhouse/"beta-1.0-py3-none-any.whl").unlink()
            self.assertFalse(check(1)["target_checked"])
            self.assertEqual(hashlib.sha256(contract.read_bytes()).hexdigest(),pin)
            print(f"pip-target-review: {5*len(prefixes)} source/portable/installed controls")
