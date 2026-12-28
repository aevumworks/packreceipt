"""Compute logical bytes of explicitly selected tensor ports, never runtime VRAM."""
import argparse
import hashlib
import json
from pathlib import Path
from examples.onnx_external_range_review import graph_bytes,FIXED_WIDTH
from examples.onnx_interface_review import observe_bytes,normalized

MAX=2**63-1
def uint(x):return type(x) is int and 0<=x<=MAX
def hex64(x):return type(x) is str and len(x)==64 and all(c in "0123456789abcdef" for c in x)
def calculate(interface,selected,symbols,limit):
    # Exact label normalization also validates names/shape/default declarations.
    i=normalized(interface,"exact")
    if type(selected) is not list or not 1<=len(selected)<=4096 or type(symbols) is not dict or not uint(limit):
        raise ValueError("budget declaration")
    if any(type(k) is not str or not k or not uint(v) for k,v in symbols.items()):raise ValueError("symbol assignments")
    by={(role,p["name"]):p for role in ("inputs","outputs") for p in i[role]}
    seen=set();used=set();total=0;rows=[]
    for s in selected:
        if type(s) is not dict or set(s)!={"role","name"} or type(s["role"]) is not str or type(s["name"]) is not str:
            raise ValueError("selection declaration")
        k=(s["role"],s["name"])
        if k in seen or k not in by:raise ValueError("ambiguous or missing selected port")
        seen.add(k);p=by[k]
        if p["dtype"] not in FIXED_WIDTH or p["shape"] is None:raise ValueError("unsupported port width/rank")
        count=1
        for d in p["shape"]:
            if type(d) is dict:
                label=d["symbol"]
                if label not in symbols:raise ValueError("unassigned symbolic dimension")
                used.add(label);d=symbols[label]
            if d is None:raise ValueError("unknown dimension")
            count*=d
            if count>MAX:raise ValueError("arithmetic budget")
        size=count*FIXED_WIDTH[p["dtype"]];total+=size
        if total>MAX:raise ValueError("arithmetic budget")
        rows.append({"role":k[0],"name":k[1],"dtype":p["dtype"],"logical_bytes":size})
    if used!=set(symbols):raise ValueError("unused symbol assignment")
    return {"matches":total<=limit,"logical_bytes":total,"limit_bytes":limit,"ports":rows,
            "runtime_memory_measured":False}
def review(graph,contract):
    if type(contract) is not dict or set(contract)!={"schema","graph_sha256","selected","symbols","limit_bytes"} or contract["schema"]!="packreceipt.onnx-port-budget.v1" or not hex64(contract["graph_sha256"]):
        raise ValueError("contract")
    if hashlib.sha256(graph).hexdigest()!=contract["graph_sha256"]:raise ValueError("graph pin")
    return calculate(observe_bytes(graph),contract["selected"],contract["symbols"],contract["limit_bytes"])
def unique(pairs):
    r={}
    for k,v in pairs:
        if k in r:raise ValueError("duplicate key")
        r[k]=v
    return r
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("graph",type=Path);p.add_argument("contract",type=Path);p.add_argument("--require-contract-sha256",required=True);a=p.parse_args()
    try:
        with a.contract.open("rb") as f:b=f.read(1024*1024+1)
        if len(b)>1024*1024 or hashlib.sha256(b).hexdigest()!=a.require_contract_sha256:raise ValueError("contract pin")
        c=json.loads(b,object_pairs_hook=unique);r=review(graph_bytes(a.graph),c)
    except (ValueError,TypeError,OSError,ImportError,UnicodeError,RuntimeError,RecursionError):p.exit(2,"ONNX port budget evidence unavailable\n")
    print(json.dumps(r,sort_keys=True));return int(not r["matches"])
if __name__=="__main__":raise SystemExit(main())
