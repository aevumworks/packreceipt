"""Replay two bounded GLB delivery contracts on nine actual Blender exports."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parent
def run():
    manifest=json.loads((ROOT/"manifest.json").read_bytes())
    for name,digest in manifest["sha256"].items():
        if hashlib.sha256((ROOT/name).read_bytes()).hexdigest()!=digest:
            raise ValueError("fixture hash mismatch")
    results=[]
    for case in manifest["cases"]:
        artifact=ROOT/case["artifact"];approved=ROOT/case["approved"]
        script,flag=("glb_mesh_roster_review.py","--roster-sha256") if case["contract"]=="roster" else ("glb_origin_review.py","--approved-sha256")
        proc=subprocess.run([sys.executable,"-I","-S",str(ROOT/script),str(approved),str(artifact),
                             flag,manifest["sha256"][case["approved"]]],capture_output=True)
        result=json.loads(proc.stdout)
        if (proc.returncode,result)!=(case["exit"],case["report"]):
            raise ValueError("unexpected contract result")
        if hashlib.sha256(artifact.read_bytes()).hexdigest()!=manifest["sha256"][case["artifact"]]:
            raise ValueError("artifact changed")
        results.append(dict(artifact=case["artifact"],contract=case["contract"],code=proc.returncode,report=result))
    return results

if __name__=="__main__":print(json.dumps(run(),indent=2))
