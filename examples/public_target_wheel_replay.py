"""Actual offline pip --target updates of two pinned public idna wheels."""
import hashlib
import importlib.metadata
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from packreceipt.wheel_target_review import review


def snapshot(path):
    return {p.relative_to(path).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
            for p in path.rglob("*") if p.is_file()}


def replay(wheelhouse):
    pins=json.loads(Path(__file__).with_name("public-target-wheel-pins.json").read_text())
    old, new = [wheelhouse/pins[v]["filename"] for v in ("3.9","3.10")]
    for v,p in (("3.9",old),("3.10",new)):
        assert hashlib.sha256(p.read_bytes()).hexdigest()==pins[v]["sha256"]
    result=[]
    with tempfile.TemporaryDirectory() as tmp:
        for mode in ("fresh","plain","upgrade"):
            root=Path(tmp).resolve()/mode
            def install(wheel,upgrade=False):
                proc=subprocess.run([sys.executable,"-m","pip","--isolated","--disable-pip-version-check",
                    "install","--no-index","--no-deps","--no-compile","--target",str(root),
                    *(["--upgrade"] if upgrade else []),str(wheel)],
                    capture_output=True,timeout=60,check=True)
                return {"exit":proc.returncode,
                        "success_message":b"Successfully installed" in proc.stdout,
                        "existing_directory_warning":b"already exists" in proc.stderr}
            if mode!="fresh":
                install(old)
            outcome=install(new,mode=="upgrade")
            before=snapshot(root)
            r=review(new,pins["3.10"]["sha256"],root)
            assert before==snapshot(root)
            result.append({"mode":mode,"pip":outcome,
                "metadata_versions":sorted(d.version for d in importlib.metadata.distributions(path=[str(root)])),
                "receipt":r})
        assert [r["receipt"]["matched"] for r in result]==[True,False,False]
        assert [len(r["receipt"]["issues"]) for r in result]==[0,4,0]
        assert [r["metadata_versions"] for r in result]==[["3.10"],["3.10","3.9"],["3.10","3.9"]]
    return {"pip_version":importlib.metadata.version("pip"),"results":result}


if __name__=="__main__":
    print(json.dumps(replay(Path(sys.argv[1]).resolve()),sort_keys=True,indent=2))
