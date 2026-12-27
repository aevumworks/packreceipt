"""Confirm source, portable and actually installed commands use the same receipt."""
import hashlib
import importlib.metadata
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile

from examples.wheel_tag_replay import write_variant
from packreceipt import __version__


ROOT=Path(__file__).resolve().parents[1]


class PackagedWheelReview(unittest.TestCase):
    def test_actual_source_zipapp_installed_receipts(self):
        try:
            if int(importlib.metadata.version("setuptools").split(".")[0]) < 77:
                self.skipTest("requires setuptools>=77")
            importlib.metadata.version("wheel")
        except importlib.metadata.PackageNotFoundError:
            self.skipTest("optional native build dependencies")
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            folder=root/"中文 空格";folder.mkdir()
            record="fixture-1.0.dist-info/RECORD"
            metadata="fixture-1.0.dist-info/WHEEL"
            source={"fixture/__init__.py":b"# benign fixture\n",
                    metadata:b"Wheel-Version: 1.0\nRoot-Is-Purelib: true\nTag: py3-none-any\n",
                    "fixture-1.0.dist-info/entry_points.txt":b"[console_scripts]\nfixture=fixture:approved\n",
                    record:b""}
            approved=folder/"fixture-1.0-py3-none-any.whl"
            write_variant(approved,source,record)
            alternate=root/"alternate";alternate.mkdir()
            wrong=alternate/approved.name
            write_variant(wrong,{**source,metadata:source[metadata].replace(b"py3-none-any",b"cp39-cp39-win_amd64")},record)
            contract=root/"contract.json"
            contract.write_text(json.dumps({"fixture":"fixture:approved"}),encoding="utf-8")
            wrong_contract=root/"wrong.json"
            wrong_contract.write_text(json.dumps({"fixture":"fixture:other"}),encoding="utf-8")
            corrupt_dir=root/"corrupt";corrupt_dir.mkdir()
            corrupt=corrupt_dir/approved.name
            with zipfile.ZipFile(approved) as src, zipfile.ZipFile(corrupt,"w") as dst:
                for n in src.namelist():
                    dst.writestr(n,b"wrong" if n=="fixture/__init__.py" else src.read(n))
            invalid=root/"invalid.whl";invalid.write_bytes(b"not a wheel")
            dist=root/"dist";wheel_dir=root/"wheel";wheel_dir.mkdir()
            subprocess.run([sys.executable,"scripts/build_release.py","--out-dir",str(dist)],
                           cwd=ROOT,check=True,capture_output=True,timeout=120)
            subprocess.run([sys.executable,"scripts/build_wheel.py","--out-dir",str(wheel_dir)],
                           cwd=ROOT,check=True,capture_output=True,timeout=120)
            installed=root/"installed"
            wheel,=wheel_dir.glob("*.whl")
            subprocess.run([sys.executable,"-m","pip","install","--no-index","--no-deps",
                            "--target",str(installed),str(wheel)],cwd=root,check=True,capture_output=True,timeout=120)
            prefixes=[([sys.executable,"-S","-B","-m","packreceipt"],ROOT),
                      ([sys.executable,"-I",str(dist/f"packreceipt-{__version__}.pyz")],root),
                      ([sys.executable,"-I","-B","-c",
                        "import sys; sys.path.insert(0,sys.argv.pop(1)); from packreceipt.__main__ import main; raise SystemExit(main())",
                        str(installed)],root)]
            cases=[(approved,contract,0),(wrong,contract,1),(approved,wrong_contract,1),
                   (corrupt,contract,1),(invalid,contract,2)]
            original={p:p.read_bytes() for p in (approved,wrong,contract,wrong_contract,corrupt,invalid)}
            for path,policy,status in cases:
                outputs=[]
                for prefix,cwd in prefixes:
                    proc=subprocess.run(prefix+["wheel-review",str(path),"--require-universal",
                                                  "--console-contract",str(policy)],cwd=cwd,timeout=60,capture_output=True)
                    self.assertEqual(proc.returncode,status,proc.stderr)
                    outputs.append(proc.stdout)
                self.assertEqual(outputs[0],outputs[1]);self.assertEqual(outputs[0],outputs[2])
                if status==2:self.assertEqual(outputs[0],b"")
                else:
                    result=json.loads(outputs[0])
                    self.assertEqual(result["artifact_sha256"],hashlib.sha256(original[path]).hexdigest())
                    self.assertEqual(result["matched"],status==0)
                    if path==wrong:
                        self.assertTrue(result["checks"]["record"]["matched"])
                        self.assertFalse(result["checks"]["compatibility"]["matched"])
                    if policy==wrong_contract:
                        self.assertFalse(result["checks"]["console_scripts"]["matched"])
                    if path==corrupt:self.assertFalse(result["checks"]["record"]["matched"])
            self.assertEqual(original,{p:p.read_bytes() for p in original})
            print("wheel-review: 15 source/zipapp/installed commands, exact agreement, zero input modification")
