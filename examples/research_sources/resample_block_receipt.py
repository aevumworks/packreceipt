"""Audit exact repeated draw blocks under a caller-declared distinct-worker plan."""
import argparse
import json
import re
from pathlib import Path

def review(plan,observed):
    if not isinstance(plan,dict) or not isinstance(observed,list):
        raise ValueError("expected plan and observation list")
    ids=plan.get("worker_ids"); draws=plan.get("draws_per_worker")
    context=plan.get("context_sha256")
    valid=lambda x: isinstance(x,str) and re.fullmatch(r"[0-9a-f]{64}",x) is not None
    if (not isinstance(ids,list) or not ids or not all(isinstance(x,str) and x for x in ids)
        or len(ids)!=len(set(ids)) or type(draws) is not int or draws<=0 or not valid(context)):
        raise ValueError("invalid approved worker roster or context")
    rows={}
    for row in observed:
        if not isinstance(row,dict) or set(row)!={"worker_id","draws","sha256","context_sha256"}:
            raise ValueError("invalid observation")
        i=row["worker_id"]
        if not isinstance(i,str) or i in rows or i not in ids:
            raise ValueError("duplicate or unexpected worker")
        if type(row["draws"]) is not int or row["draws"]<=0 or not valid(row["sha256"]) or not valid(row["context_sha256"]):
            raise ValueError("invalid observation values")
        rows[i]=row
    missing=[]; mismatch=[]; groups={}
    for i in ids:
        row=rows.get(i)
        if row is None:
            missing.append(i);continue
        if row["draws"]!=draws or row["context_sha256"]!=context:
            mismatch.append(i);continue
        groups.setdefault(row["sha256"],[]).append(i)
    duplicate=[members for members in groups.values() if len(members)>1]
    return {"schema":"ranklineage.resample-block.v1","complete":not(missing or mismatch),
            "all_declared_blocks_distinct":not(missing or mismatch or duplicate),
            "expected_worker_count":len(ids),"observed_worker_count":len(rows),
            "missing_workers":missing,"mismatched_workers":mismatch,
            "duplicate_full_blocks":duplicate,"distinct_verified_block_count":len(groups)}

def load(path):
    def unique(pairs):
        d={}
        for k,v in pairs:
            if k in d: raise ValueError("duplicate JSON member")
            d[k]=v
        return d
    with Path(path).open("rb") as f: raw=f.read(4*1024*1024+1)
    if len(raw)>4*1024*1024: raise ValueError("input exceeds 4 MiB")
    return json.loads(raw.decode("utf-8"),object_pairs_hook=unique)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("plan");p.add_argument("observed")
    a=p.parse_args()
    try: r=review(load(a.plan),load(a.observed))
    except (ValueError,TypeError,OSError,RecursionError) as e: p.error(str(e))
    print(json.dumps(r,indent=2))
    return 0 if r["all_declared_blocks_distinct"] else 1
if __name__=="__main__": raise SystemExit(main())
