"""Independent model input acceptance: bind shard and runtime approvals in one plan."""
import hashlib
import json
from pathlib import Path
import re
from .safetensors_index_review import review_path as shard_review,filename
from .uv_runtime_review import review_path as runtime_review,decode

LIMIT=128*1024
DIGEST=re.compile(r"[0-9a-f]{64}\Z")

def plan_read(path,pin):
    with Path(path).open("rb") as f:raw=f.read(LIMIT+1)
    if len(raw)>LIMIT or hashlib.sha256(raw).hexdigest()!=pin:raise ValueError("approved model plan digest mismatch")
    obj=decode(raw)
    if set(obj)!={"schema","index_sha256","runtime_contract_sha256","shards"} or obj["schema"]!="model-input-review-v1":
        raise ValueError("explicit model input plan required")
    for k in ("index_sha256","runtime_contract_sha256"):
        if type(obj[k]) is not str or not DIGEST.fullmatch(obj[k]):raise ValueError("expected evidence pin required")
    names=obj["shards"]
    if type(names) is not list or not 1<=len(names)<=1024:raise ValueError("bounded actual shard roster required")
    for name in names:filename(name)
    if len(set(names))!=len(names) or len({n.casefold() for n in names})!=len(names):
        raise ValueError("ambiguous approved shard names")
    return obj

def result(call):
    try:
        r=call()
        return {"status":"match" if r["matches"] else "mismatch","receipt":r}
    except (OSError,ValueError,TypeError,KeyError,RecursionError,OverflowError):
        return {"status":"unavailable"}

def review(plan,index,shards,runtime_contract,metadata,pin):
    p=plan_read(plan,pin)
    names=[filename(Path(x).name) for x in shards]
    if len(names)>1024 or len(set(names))!=len(names) or len({n.casefold() for n in names})!=len(names):
        raise ValueError("ambiguous actual shard names")
    actual=set(names);approved=set(p["shards"])
    roster={"status":"match" if actual==approved else "mismatch","missing":sorted(approved-actual),"unexpected":sorted(actual-approved)}
    weights=result(lambda:shard_review(index,shards,p["index_sha256"]))
    environment=result(lambda:runtime_review(runtime_contract,metadata,p["runtime_contract_sha256"]))
    states=[x["status"] for x in (roster,weights,environment)]
    status="unavailable" if "unavailable" in states else "mismatch" if "mismatch" in states else "match"
    return {"status":status,"matches":status=="match","exit_code":{"match":0,"mismatch":1,"unavailable":2}[status],
            "approved_plan_sha256":pin,"shard_roster":roster,"weights":weights,"runtime":environment,
            "scope":"pinned model input metadata only; no weight payload, actual imports, accelerator readiness or launch authorization"}

def main():
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    add_arguments(p)
    return run(p.parse_args())

def add_arguments(p):
    p.add_argument("plan",type=Path)
    p.add_argument("--index",type=Path,required=True)
    p.add_argument("--shard",type=Path,action="append",required=True)
    p.add_argument("--runtime-contract",type=Path,required=True)
    p.add_argument("--metadata",type=Path,required=True)
    p.add_argument("--require-plan-sha256",required=True)
    return p

def run(a):
    try:r=review(a.plan,a.index,a.shard,a.runtime_contract,a.metadata,a.require_plan_sha256)
    except (OSError,ValueError,TypeError,KeyError,RecursionError,OverflowError):
        print(json.dumps({"status":"unavailable","matches":False,"exit_code":2},sort_keys=True));return 2
    print(json.dumps(r,sort_keys=True));return r["exit_code"]

if __name__=="__main__":raise SystemExit(main())
