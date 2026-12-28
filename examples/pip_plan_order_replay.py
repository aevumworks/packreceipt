"""Actual local pip plans across all permutations of a fictional request roster."""
import hashlib
import itertools
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from examples.wheel_dependency_replay import wheel
from packreceipt.pip_plan_review import observed_plan

ROOT=Path(__file__).resolve().parents[1]
PACKAGES=("fixtureleft","fixtureright","fixturecore")
ARGS=list(itertools.permutations(PACKAGES))
LABELS=["-".join(x) for x in ARGS]


def replay():
    with TemporaryDirectory() as td:
        root=Path(td);pool=root/"pool";pool.mkdir()
        declarations=[("fixturecore","1.0",""),("fixturecore","2.0",""),
                      ("fixtureleft","1.0","Requires-Dist: fixturecore==1.0\n"),
                      ("fixtureleft","2.0","Requires-Dist: fixturecore==2.0\n"),
                      ("fixtureright","1.0","Requires-Dist: fixturecore==2.0\n"),
                      ("fixtureright","2.0","Requires-Dist: fixturecore==1.0\n")]
        wheels={(n,v):wheel(pool,n,v,req) for n,v,req in declarations}
        approved={"fixtureleft":"2.0","fixtureright":"1.0","fixturecore":"2.0"}
        roster={n:{"version":v,"sha256":hashlib.sha256(wheels[(n,v)].read_bytes()).hexdigest()} for n,v in approved.items()}
        contract=root/"approval.json"
        contract.write_text(json.dumps({"roster":roster,"cases":LABELS}),encoding="utf8")
        pin=hashlib.sha256(contract.read_bytes()).hexdigest()
        env={**{k:v for k,v in os.environ.items() if not k.startswith("PIP_")},
             "PIP_CONFIG_FILE":os.devnull,"PIP_NO_INDEX":"1","PIP_DISABLE_PIP_VERSION_CHECK":"1","PYTHONNOUSERSITE":"1"}
        results={}
        for constrained in (False,True):
            reports=[];selected=[]
            for i,order in enumerate(ARGS):
                dest=root/f"{constrained}-{i}.json"
                args=[x+"==2.0" if constrained and x=="fixturecore" else x for x in order]
                proc=subprocess.run([sys.executable,"-m","pip","install","--dry-run","--ignore-installed","--no-index",
                    "--no-cache-dir","--only-binary=:all:","--find-links",str(pool),"--report",str(dest),*args],
                    env=env,cwd=root,capture_output=True,timeout=45)
                if proc.returncode:raise RuntimeError("synthetic pip resolution failed")
                planned=observed_plan(json.loads(dest.read_text(encoding="utf8")))
                selected.append({"case":LABELS[i],"versions":{n:v["version"] for n,v in planned.items()}})
                reports.extend(["--report",LABELS[i],str(dest)])
            cmd=[sys.executable,"-S","-B","-m","packreceipt","pip-plan-matrix-review",str(contract),
                 "--require-contract-sha256",pin]
            r=subprocess.run(cmd+reports,cwd=ROOT,capture_output=True,timeout=30)
            verdict=json.loads(r.stdout)
            if r.returncode!=(0 if constrained else 1):raise RuntimeError("matrix expectation")
            results["constrained" if constrained else "unconstrained"]={
                "selected":selected,"exit":r.returncode,"counts":verdict["counts"],
                "distinct_rosters":len({tuple(sorted(row["versions"].items())) for row in selected})}
            if not constrained:
                dropped=subprocess.run(cmd+reports[:3],cwd=ROOT,capture_output=True)
                # first case is matching; other five reports are absent.
                assert dropped.returncode==2
        assert results["unconstrained"]["counts"]=={"matched":3,"different":3,"unavailable":0}
        assert results["constrained"]["counts"]=={"matched":6,"different":0,"unavailable":0}
        return {"pip":subprocess.check_output([sys.executable,"-m","pip","--version"],text=True).split()[1],
                "network_index_used":False,"candidate_code_executed":False,"cases":results}


if __name__=="__main__":
    print(json.dumps(replay(),sort_keys=True,indent=2))
