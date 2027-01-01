"""Review every clause in an explicit numeric-release conjunction."""
import argparse
import json
import re
from packreceipt.version_gate_receipt import expected,release

OP={"==":"eq","!=":"ne","<":"lt","<=":"le",">":"gt",">=":"ge"}

def review(version,specifiers,observed=None):
    release(version)
    if type(specifiers) is not str or len(specifiers)>4096:raise ValueError("bounded conjunction required")
    clauses=specifiers.split(',')
    if not 1<=len(clauses)<=128:raise ValueError("bounded clause roster")
    rows=[]
    for i,clause in enumerate(clauses):
        m=re.fullmatch(r'\s*(==|!=|<=|>=|<|>)\s*([0-9.]+)\s*',clause)
        if not m:raise ValueError("explicit numeric-release comparison required")
        op,target=m.groups()
        rows.append({"index":i,"operator":op,"required_release":target,
                     "satisfied":expected(version,target)[OP[op]]})
    all_satisfied=all(r['satisfied'] for r in rows)
    if observed is not None and observed not in ("pass","reject","error"):
        raise ValueError("explicit observed outcome required")
    return {"version":version,"clauses":rows,"all_satisfied":all_satisfied,
            "observed":observed,"matches":None if observed is None else observed==("pass" if all_satisfied else "reject")}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--version',required=True);p.add_argument('--specifiers',required=True);p.add_argument('--observed',choices=['pass','reject','error']);a=p.parse_args()
    try:r=review(a.version,a.specifiers,a.observed)
    except ValueError as e:p.error(str(e))
    print(json.dumps(r));return 0 if (r["matches"] if a.observed is not None else r["all_satisfied"]) else 1
if __name__=='__main__':raise SystemExit(main())
