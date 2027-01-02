"""Verify bounded trusted Safetensors file logical payload against approved tensor hashes."""
import argparse,hashlib,json,math
from pathlib import Path
from packreceipt.safetensors_index_review import decode,WIDTH
MAX_FILE=64*1024*1024

def capture(raw):
    if type(raw) is not bytes or not 10<=len(raw)<=MAX_FILE:raise ValueError("file budget")
    n=int.from_bytes(raw[:8],"little")
    if not 2<=n<=min(8*1024*1024,len(raw)-8):raise ValueError("header extent")
    header=decode(raw[8:8+n]);meta=header.pop("__metadata__",{})
    if type(meta) is not dict or any(type(v) is not str for v in meta.values()) or not 1<=len(header)<=4096:
        raise ValueError("metadata roster")
    total=len(raw)-8-n;spans=[];result={}
    for name,t in header.items():
        if not name or type(t) is not dict or set(t)!={"dtype","shape","data_offsets"} or t["dtype"] not in WIDTH:
            raise ValueError("unsupported tensor profile")
        shape=t["shape"];offsets=t["data_offsets"]
        if type(shape) is not list or len(shape)>64 or any(type(x) is not int or not 0<=x<2**63 for x in shape):
            raise ValueError("shape")
        if type(offsets) is not list or len(offsets)!=2 or any(type(x) is not int or not 0<=x<=total for x in offsets):
            raise ValueError("offset")
        a,b=offsets
        if b-a!=math.prod(shape)*WIDTH[t["dtype"]]:raise ValueError("payload size")
        spans.append((a,b));result[name]=dict(dtype=t["dtype"],shape=shape,sha256=hashlib.sha256(memoryview(raw)[8+n+a:8+n+b]).hexdigest())
    pos=0
    for a,b in sorted(spans):
        if a!=pos:raise ValueError("payload not contiguous")
        pos=b
    if pos!=total:raise ValueError("payload coverage")
    return result

def review(approved,observed):
    if type(approved) is not dict or not 1<=len(approved)<=4096:raise ValueError("tensor roster")
    for name,t in approved.items():
        if (type(name) is not str or not name or type(t) is not dict or set(t)!={"dtype","shape","sha256"}
            or t["dtype"] not in WIDTH or type(t["shape"]) is not list or any(type(x) is not int or x<0 for x in t["shape"])
            or type(t["sha256"]) is not str or len(t["sha256"])!=64 or any(c not in "0123456789abcdef" for c in t["sha256"])):
            raise ValueError("invalid approved tensor")
    missing=sorted(set(approved)-set(observed));extra=sorted(set(observed)-set(approved))
    shared=set(approved)&set(observed)
    changed=sorted(k for k in shared if approved[k]!=observed[k])
    return dict(accepted=not missing and not extra and not changed,missing=missing,extra=extra,changed=changed)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("plan",type=Path);p.add_argument("tensor",type=Path);p.add_argument("--sha256",required=True);a=p.parse_args()
    try:
        with a.plan.open("rb") as f:b=f.read(4*1024*1024+1)
        if len(b)>4*1024*1024 or hashlib.sha256(b).hexdigest()!=a.sha256:raise ValueError("plan pin")
        with a.tensor.open("rb") as f:raw=f.read(MAX_FILE+1)
        r=review(decode(b),capture(raw))
    except (OSError,ValueError,KeyError,TypeError,OverflowError,RecursionError):
        print(json.dumps({"accepted":False,"error":"unavailable or invalid evidence"}));return 2
    print(json.dumps(r));return int(not r["accepted"])
if __name__=="__main__":raise SystemExit(main())
