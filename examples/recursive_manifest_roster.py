"""Read-only membership and repeated-occurrence receipt for explicit manifest lists."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

def roster(values,unique=False):
    if type(values) is not list or len(values)>500000:
        raise ValueError("bounded path roster")
    for p in values:
        if (type(p) is not str or not p or len(p)>2048 or "\0" in p or "\\" in p or p.startswith("/") or
            any(c in ("",".","..") for c in p.split("/"))):
            raise ValueError("literal relative POSIX path required")
    counts=Counter(values)
    if unique and len(counts)!=len(values):raise ValueError("approved roster must be unique")
    return counts

def review(approved,intermediate,candidate):
    expected=roster(approved,True)
    def compare(values):
        actual=roster(values)
        missing=sorted(expected.keys()-actual.keys());extra=sorted(actual.keys()-expected.keys())
        return {"matched_membership":not missing and not extra,"occurrences":sum(actual.values()),
                "unique_members":len(actual),"repeated_occurrences":sum(actual.values())-len(actual),
                "missing":missing,"unexpected":extra}
    a,b=compare(intermediate),compare(candidate)
    return {"matched":a["matched_membership"] and b["matched_membership"],"baseline":a,"candidate":b}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("approved",type=Path);p.add_argument("baseline",type=Path);p.add_argument("candidate",type=Path);p.add_argument("--require-approved-sha256",required=True);a=p.parse_args()
    def read(path):
        with path.open("rb") as f:raw=f.read(64*1024*1024+1)
        if len(raw)>64*1024*1024:raise ValueError("input budget")
        return raw
    try:
        raw=read(a.approved)
        if hashlib.sha256(raw).hexdigest()!=a.require_approved_sha256:raise ValueError("approval pin")
        r=review(json.loads(raw),json.loads(read(a.baseline)),json.loads(read(a.candidate)))
    except (OSError,ValueError,TypeError,RecursionError):p.exit(2,"Manifest membership evidence unavailable\n")
    print(json.dumps(r,sort_keys=True));return int(not r["matched"])
if __name__=="__main__":raise SystemExit(main())
