"""Actually build/install/run same-source fictional wheels, no package index."""
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import zipfile

from scripts.wheel_entrypoint_review import review

CONFIG="""[build-system]
requires = ["setuptools", "wheel"]
build-backend = "setuptools.build_meta"
[project]
name = "entryreceiptfixture"
version = "0.0.1"
[project.scripts]
receipt-fixture = "entryreceiptfixture:{target}"
[tool.setuptools]
packages = ["entryreceiptfixture"]
"""
SOURCE=b'def approved():\n    print("APPROVED")\n    return 0\ndef other():\n    print("OTHER")\n    return 0\n'


def replay():
    rows=[]
    with TemporaryDirectory() as td:
        root=Path(td)
        env=dict(os.environ,PIP_NO_INDEX="1",PIP_DISABLE_PIP_VERSION_CHECK="1",PYTHONNOUSERSITE="1")
        contract={"receipt-fixture":"entryreceiptfixture:approved"}
        approved_path=root/"approved.json";approved_path.write_text(json.dumps(contract),encoding="utf-8")
        for target,want,expected_match in (("approved","APPROVED",True),("other","OTHER",False)):
            source=root/target/"src";package=source/"entryreceiptfixture";package.mkdir(parents=True)
            (package/"__init__.py").write_bytes(SOURCE)
            (source/"pyproject.toml").write_text(CONFIG.format(target=target),encoding="utf-8")
            out=source.parent/"wheel";out.mkdir()
            build=subprocess.run([sys.executable,"-m","pip","wheel","--no-index","--no-deps","--no-build-isolation",
                                  "--wheel-dir",str(out),str(source)],check=True,capture_output=True,env=env,timeout=60)
            wheel,=out.glob("*.whl")
            with zipfile.ZipFile(wheel) as z:assert z.read("entryreceiptfixture/__init__.py")==SOURCE
            receipt=review(wheel,contract);assert receipt["record_matches"] and receipt["matched"]==expected_match
            install_dir=source.parent/"installed"
            installed=subprocess.run([sys.executable,"-m","pip","install","--no-index","--no-deps","--target",
                                       str(install_dir),str(wheel)],check=True,capture_output=True,env=env,timeout=60)
            command=install_dir/("Scripts/receipt-fixture.exe" if os.name=="nt" else "bin/receipt-fixture")
            executed=subprocess.run([str(command)],cwd=root,env=dict(env,PYTHONPATH=str(install_dir)),
                                    capture_output=True,text=True,check=True,timeout=30)
            assert executed.stdout.strip()==want
            proc=subprocess.run([sys.executable,"-B","scripts/wheel_entrypoint_review.py",str(wheel),str(approved_path)],
                                capture_output=True,text=True,timeout=30)
            assert proc.returncode==int(not expected_match) and json.loads(proc.stdout)==receipt
            rows.append({"variant":target,"build_exit":build.returncode,"install_exit":installed.returncode,
                         "runtime_exit":executed.returncode,"runtime_output":executed.stdout.strip(),
                         "package_source_matches":True,"receipt":receipt})
    return rows


if __name__=="__main__":print(json.dumps(replay(),indent=2,sort_keys=True))
