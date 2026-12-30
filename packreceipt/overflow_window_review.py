"""Review captured tokenizer overflow rows, including source ownership and offsets."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

MAX_BYTES=8*1024*1024

def unique(items):
    out={}
    for key,value in items:
        if key in out:raise ValueError("duplicate member")
        out[key]=value
    return out

def encode(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode("utf-8")

def _array_digest(values):
    # Items are already strictly validated integer or two-integer arrays.
    # Preserve the exact canonical JSON byte sequence while avoiding a
    # full row-sized intermediate string and byte copy.
    digest=hashlib.sha256(b"[")
    for start in range(0,len(values),256):
        if start:digest.update(b",")
        digest.update(encode(values[start:start+256])[1:-1])
    digest.update(b"]")
    return digest.hexdigest()

def observe(rows):
    if type(rows) is not list or not 1<=len(rows)<=1024:raise ValueError("row budget")
    counts={};result=[];total=0
    for row in rows:
        if type(row) is not dict or set(row)!={"source_id","window","input_ids","offset_mapping"}:
            raise ValueError("unsupported row")
        source,window,ids,offsets=(row[k] for k in ("source_id","window","input_ids","offset_mapping"))
        if (not isinstance(source,str) or not re.fullmatch(r"[A-Za-z0-9_.-]{1,128}",source) or type(window) is not int
            or window!=counts.get(source,0) or type(ids) is not list or not 1<=len(ids)<=4096
            or type(offsets) is not list or len(offsets)!=len(ids)):
            raise ValueError("unsupported row layout")
        counts[source]=window+1
        total+=len(ids)
        if total>262144:raise ValueError("token budget")
        if any(type(x) is not int or not 0<=x<=2**32-1 for x in ids):raise ValueError("invalid token")
        for pair in offsets:
            if type(pair) is not list or len(pair)!=2 or any(type(x) is not int for x in pair) or not 0<=pair[0]<=pair[1]<=2**32-1:
                raise ValueError("invalid offset")
        result.append((source,window,len(ids),_array_digest(ids),_array_digest(offsets)))
    return result

def compare(x,y):
    shared=zip(x,y)
    differences=[{"ordinal":i,"changed":[label for label,a,b in zip(("source_id","window","token_count","token_ids","offset_mapping"),a,b) if a!=b]}
                 for i,(a,b) in enumerate(shared) if a!=b]
    return {"matched":x==y,"approved_rows":len(x),"delivered_rows":len(y),"changed_rows":differences,
            "same_ordered_token_payloads":[r[2:4] for r in x]==[r[2:4] for r in y],
            "same_ordered_offsets":[r[4] for r in x]==[r[4] for r in y]}

def read(path,pin=None):
    with path.open("rb") as f:raw=f.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES or (pin is not None and hashlib.sha256(raw).hexdigest()!=pin):
        raise ValueError("byte limit or pin mismatch")
    return observe(json.loads(raw.decode("utf-8"),object_pairs_hook=unique))

def add_arguments(p):
    p.add_argument("approved",type=Path);p.add_argument("delivered",type=Path)
    p.add_argument("--require-approved-sha256",required=True)


def run_review(a):
    try:
        if not re.fullmatch("[0-9a-f]{64}",a.require_approved_sha256):raise ValueError("pin")
        r=compare(read(a.approved,a.require_approved_sha256),read(a.delivered))
    except (OSError,ValueError,TypeError,KeyError,RecursionError):
        print("overflow row evidence unavailable",file=sys.stderr);return 2
    print(json.dumps(r,sort_keys=True));return int(not r["matched"])
