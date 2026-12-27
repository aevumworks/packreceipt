"""Actual offline pip dry-run plans with same-version wheel substitution."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import zipfile
from examples.wheel_dependency_replay import wheel
from examples.wheel_tag_replay import write_variant

ROOT=Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def replay():
    with TemporaryDirectory() as tmp:
        root=Path(tmp)
        folders={name:root/name for name in ("approved","substitute","newer","missing")}
        for folder in folders.values():folder.mkdir()
        app=wheel(root,"packreceipt_demo_app","1.0","Requires-Dist: packreceipt_demo_dep>=1.0\n")
        approved_dep=wheel(folders["approved"],"packreceipt_demo_dep","1.0","")
        substitute=folders["substitute"]/approved_dep.name
        with zipfile.ZipFile(approved_dep) as archive:parts={n:archive.read(n) for n in archive.namelist()}
        record,=[n for n in parts if n.endswith(".dist-info/RECORD")]
        write_variant(substitute,{**parts,"packreceipt_demo_dep/__init__.py":b"# different benign bytes, same version\n"},record)
        newer=wheel(folders["newer"],"packreceipt_demo_dep","2.0","")
        dropped=wheel(folders["missing"],"packreceipt_demo_app","1.0","")
        expected={"packreceipt-demo-app":{"version":"1.0","sha256":sha(app)},
                  "packreceipt-demo-dep":{"version":"1.0","sha256":sha(approved_dep)}}
        contract=root/"approved-plan-contract.json";contract.write_text(json.dumps(expected),encoding="utf8")
        pin=sha(contract)
        env={**{k:v for k,v in os.environ.items() if not k.startswith("PIP_")},"PIP_CONFIG_FILE":os.devnull,
             "PIP_NO_INDEX":"1","PIP_DISABLE_PIP_VERSION_CHECK":"1","PYTHONNOUSERSITE":"1"}
        cases=[("approved",app,0,[],[],[]),("substitute",app,1,[],[],["packreceipt-demo-dep"]),
               ("newer",app,1,[],["packreceipt-demo-dep"],["packreceipt-demo-dep"]),
               ("missing",dropped,1,["packreceipt-demo-dep"],[],["packreceipt-demo-app"])]
        output={}
        for name,source,status,missing,version,digest in cases:
            report=root/(name+".json")
            proc=subprocess.run([sys.executable,"-m","pip","install","--dry-run","--ignore-installed","--no-index",
                "--no-cache-dir","--only-binary=:all:","--find-links",str(folders[name]),"--report",str(report),str(source)],
                env=env,cwd=root,capture_output=True,timeout=60)
            if proc.returncode:raise RuntimeError("offline pip resolution failed")
            run=subprocess.run([sys.executable,"-S","-B","-m","packreceipt","pip-plan-review",str(contract),str(report),
                                "--require-contract-sha256",pin],cwd=ROOT,capture_output=True,timeout=30)
            if run.returncode!=status:raise RuntimeError(f"plan verdict mismatch {name}: {run.returncode} {run.stderr!r}")
            observed=json.loads(run.stdout)
            if (observed["missing"],observed["version_changed"],observed["sha256_changed"],observed["unexpected"])!=(missing,version,digest,[]):
                raise RuntimeError("plan details mismatch")
            if observed["contract_sha256"]!=pin or observed["report_sha256"]!=sha(report):raise RuntimeError("plan evidence pin mismatch")
            output[name]={k:observed[k] for k in ("matched","planned_count","missing","version_changed","sha256_changed")}
            output[name]["pip_exit"]=proc.returncode
        return {"cases":output,"network_index_used":False,"candidate_code_executed":False}


if __name__=="__main__":
    print(json.dumps(replay(),sort_keys=True,indent=2))
