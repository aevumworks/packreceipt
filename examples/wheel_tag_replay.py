"""Build a benign wheel, change one compatibility declaration, compare real pip outcomes."""
import base64
import csv
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import zipfile

from examples.wheel_entrypoint_replay import CONFIG,SOURCE
from scripts.wheel_tag_review import review


def write_variant(path,parts,record):
    # Generate a fully internally consistent RECORD after the metadata edit.
    output=io.StringIO(newline="")
    csv.writer(output,lineterminator="\n").writerows(
        [n,"",""] if n==record else
        [n,"sha256="+base64.urlsafe_b64encode(hashlib.sha256(b).digest()).decode().rstrip("="),str(len(b))]
        for n,b in parts.items())
    with zipfile.ZipFile(path,"w") as archive:
        for n,b in parts.items():archive.writestr(n,output.getvalue().encode() if n==record else b)


def replay():
    results=[]
    with TemporaryDirectory() as tmp:
        root=Path(tmp)
        source=root/"src";pkg=source/"entryreceiptfixture";pkg.mkdir(parents=True)
        (pkg/"__init__.py").write_bytes(SOURCE)
        (source/"pyproject.toml").write_text(CONFIG.format(target="approved"),encoding="utf-8")
        original=root/"wheel";original.mkdir()
        env=dict(os.environ,PIP_NO_INDEX="1",PIP_DISABLE_PIP_VERSION_CHECK="1",PYTHONNOUSERSITE="1")
        subprocess.run([sys.executable,"-m","pip","wheel","--no-index","--no-deps","--no-build-isolation",
                        "-w",str(original),str(source)],capture_output=True,check=True,timeout=60,env=env)
        wheel,=original.glob("*.whl")
        with zipfile.ZipFile(wheel) as archive:parts={n:archive.read(n) for n in archive.namelist()}
        member,=[n for n in parts if n.endswith(".dist-info/WHEEL")]
        record,=[n for n in parts if n.endswith(".dist-info/RECORD")]
        metadata=parts[member]
        if b"Tag: py3-none-any" not in metadata:raise ValueError("unexpected native wheel tag")
        for name,filename,replacement in (
            ("approved",wheel.name,metadata),
            ("wrong_internal",wheel.name,metadata.replace(b"Tag: py3-none-any",b"Tag: cp39-cp39-win_amd64")),
            ("nonpure_flag",wheel.name,metadata.replace(b"Root-Is-Purelib: true",b"Root-Is-Purelib: false")),
            ("wrong_filename",wheel.name.replace("py3-none-any","cp39-cp39-win_amd64"),metadata),
        ):
            folder=root/name;folder.mkdir()
            candidate=folder/filename
            new={**parts,member:replacement}
            write_variant(candidate,new,record)
            with zipfile.ZipFile(candidate) as archive:
                if archive.read("entryreceiptfixture/__init__.py")!=SOURCE:raise ValueError("fixture source changed")
            receipt=review(candidate,True)
            installed=folder/"installed"
            install=subprocess.run([sys.executable,"-m","pip","install","--no-index","--no-deps",
                                    "--target",str(installed),str(candidate)],capture_output=True,env=env,timeout=60)
            output=None
            if install.returncode==0:
                command=[sys.executable,"-I","-c",
                         "import sys; sys.path.insert(0,sys.argv[1]); import entryreceiptfixture as f; "
                         "assert f.__file__ and __import__('pathlib').Path(f.__file__).resolve().is_relative_to(__import__('pathlib').Path(sys.argv[1]).resolve()); raise SystemExit(f.approved())",
                         str(installed)]
                run=subprocess.run(command,cwd=root,env=env,
                                   text=True,capture_output=True,check=True,timeout=30)
                output=run.stdout.strip()
            results.append({"variant":name,"install_exit":install.returncode,"runtime_output":output,"receipt":receipt})
    return results


if __name__=="__main__":print(json.dumps(replay(),sort_keys=True,indent=2))
