"""Actual offline pip hash enforcement using an independently pinned lock."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import zipfile
from examples.wheel_dependency_replay import wheel
from examples.wheel_tag_replay import write_variant

ROOT=Path(__file__).resolve().parents[1]
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()


def replay():
    with TemporaryDirectory() as tmp:
        root=Path(tmp);approved=root/"approved";approved.mkdir()
        app=wheel(approved,"packreceipt_demo_app","1.0","Requires-Dist: packreceipt_demo_dep>=1.0\n")
        dep=wheel(approved,"packreceipt_demo_dep","1.0","")
        contract=root/"approved.json"
        contract.write_text(json.dumps({"packreceipt-demo-app":{"version":"1.0","sha256":sha(app)},
                                       "packreceipt-demo-dep":{"version":"1.0","sha256":sha(dep)}}),encoding="utf8")
        pin=sha(contract);lock=root/"requirements.txt"
        run=subprocess.run([sys.executable,"-S","-B","-m","packreceipt","pip-lock",str(contract),
                            "--require-contract-sha256",pin,"--out",str(lock)],cwd=ROOT,capture_output=True,timeout=30)
        if run.returncode:raise RuntimeError("lock compilation failed")
        result=json.loads(run.stdout)
        if result["requirements_sha256"]!=sha(lock) or result["requirement_count"]!=2:raise RuntimeError("lock digest")
        saved={p:p.read_bytes() for p in (contract,lock,app,dep)}
        changed=root/"changed";shutil.copytree(approved,changed)
        with zipfile.ZipFile(dep) as src:parts={n:src.read(n) for n in src.namelist()}
        record,=[n for n in parts if n.endswith(".dist-info/RECORD")]
        write_variant(changed/dep.name,{**parts,"packreceipt_demo_dep/__init__.py":b"# substituted same-version bytes\n"},record)
        missing=root/"missing";shutil.copytree(approved,missing);(missing/dep.name).unlink()
        newer=root/"newer";shutil.copytree(missing,newer);wheel(newer,"packreceipt_demo_dep","2.0","")
        extra=root/"extra";shutil.copytree(approved,extra);wheel(extra,"packreceipt_unrequested","1.0","")
        env={**{k:v for k,v in os.environ.items() if not k.startswith("PIP_")},"PIP_CONFIG_FILE":os.devnull,
             "PIP_NO_INDEX":"1","PIP_DISABLE_PIP_VERSION_CHECK":"1","PYTHONNOUSERSITE":"1"}
        output={}
        for name,folder,status,receipt_status in (("approved",approved,0,0),("substitute",changed,1,None),
                ("missing",missing,1,None),("newer",newer,1,None),("extra_unselected",extra,0,1)):
            report=root/(name+"-pip.json")
            proc=subprocess.run([sys.executable,"-m","pip","install","--dry-run","--ignore-installed","--no-index",
                    "--no-cache-dir","--only-binary=:all:","--find-links",str(folder),"--require-hashes",
                    "-r",str(lock),"--report",str(report)],env=env,cwd=root,capture_output=True,timeout=60)
            if bool(proc.returncode)!=bool(status):raise RuntimeError(f"unexpected pip result: {name}")
            row={"pip_accepted":proc.returncode==0}
            if receipt_status is not None:
                review=subprocess.run([sys.executable,"-S","-B","-m","packreceipt","pip-plan-review",str(contract),str(report),
                                       "--require-contract-sha256",pin,"--wheelhouse",str(folder)],cwd=ROOT,capture_output=True,timeout=30)
                if review.returncode!=receipt_status:raise RuntimeError(f"unexpected inventory result: {name}")
                observed=json.loads(review.stdout)
                row["inventory_matches"]=observed["wheelhouse"]["matched"];row["plan_matches"]=observed["plan_matched"]
            output[name]=row
        if saved!={p:p.read_bytes() for p in saved}:raise RuntimeError("approved files changed")
        return {"cases":output,"network_index_used":False,"candidate_code_executed":False}


if __name__=="__main__":
    print(json.dumps(replay(),indent=2,sort_keys=True))
