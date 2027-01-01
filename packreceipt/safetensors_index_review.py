"""Header-only cross-shard tensor ownership receipt for trusted local files."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import struct
import stat

LIMIT=16*1024*1024
MAX_TENSORS=200000
WIDTH={"BOOL":1,"U8":1,"I8":1,"I16":2,"U16":2,"F16":2,"BF16":2,"I32":4,"U32":4,"F32":4,"I64":8,"U64":8,"F64":8}

def decode(raw):
    if type(raw) is not bytes or len(raw)>LIMIT:raise ValueError("bounded JSON")
    def obj(items):
        d={}
        for k,v in items:
            if k in d:raise ValueError("duplicate JSON key")
            d[k]=v
        return d
    r=json.loads(raw,object_pairs_hook=obj)
    if type(r) is not dict:raise ValueError("JSON object required")
    return r

def filename(v):
    if type(v) is not str or not v.endswith(".safetensors") or len(v)>300 or "/" in v or "\\" in v or ":" in v or "\0" in v:
        raise ValueError("exact top-level shard filename required")
    return v

def header(path):
    with Path(path).open("rb") as f:
        info=os.fstat(f.fileno())
        if not stat.S_ISREG(info.st_mode):raise ValueError("ordinary shard file required")
        size=info.st_size
        prefix=f.read(8)
        if len(prefix)!=8:raise ValueError("header prefix unavailable")
        n=struct.unpack("<Q",prefix)[0]
        if not 2<=n<=LIMIT or n>size-8:raise ValueError("header length unavailable")
        raw=f.read(n)
        if len(raw)!=n:raise ValueError("incomplete header")
    data=decode(raw)
    metadata=data.pop("__metadata__",{})
    if type(metadata) is not dict or any(type(v) is not str for v in metadata.values()) or len(data)>MAX_TENSORS:
        raise ValueError("metadata profile unavailable")
    spans=[];out={}
    for name,t in data.items():
        if not name or type(t) is not dict or set(t)!={"dtype","shape","data_offsets"} or t["dtype"] not in WIDTH:
            raise ValueError("unsupported tensor metadata profile")
        shape,offsets=t["shape"],t["data_offsets"]
        if type(shape) is not list or len(shape)>64 or any(type(d) is not int or d<0 or d>2**63-1 for d in shape):
            raise ValueError("shape unavailable")
        if type(offsets) is not list or len(offsets)!=2 or any(type(d) is not int or d<0 or d>size-8-n for d in offsets):
            raise ValueError("offsets unavailable")
        start,end=offsets;numel=math.prod(shape)
        if end-start!=numel*WIDTH[t["dtype"]]:
            raise ValueError("tensor extent differs from shape")
        spans.append((start,end));out[name]={"dtype":t["dtype"],"shape":shape,"bytes":end-start}
    pos=0
    for a,b in sorted(spans):
        if a!=pos:raise ValueError("tensor extents do not cover payload consecutively")
        pos=b
    if pos!=size-8-n:raise ValueError("declared payload extent differs from file length")
    return out,pos,n

def review(index,paths,pin):
    if hashlib.sha256(index).hexdigest()!=pin:raise ValueError("approved index digest mismatch")
    data=decode(index)
    m=data.get("weight_map");meta=data.get("metadata",{})
    if type(m) is not dict or not m or len(m)>MAX_TENSORS or type(meta) is not dict:
        raise ValueError("explicit tensor index required")
    for k,v in m.items():
        if not k or k=="__metadata__":raise ValueError("invalid tensor key")
        filename(v)
    if len(paths)>1024:raise ValueError("shard roster exceeds bound")
    roster={filename(Path(p).name):Path(p) for p in paths}
    if len(roster)!=len(paths):raise ValueError("duplicate shard path names")
    wanted=set(m.values());actual=set(roster)
    if len({n.casefold() for n in wanted})!=len(wanted) or len({n.casefold() for n in actual})!=len(actual):
        raise ValueError("ambiguous case-folded shard names")
    owners={};total=0;read=0;entries=0
    for name,path in sorted(roster.items()):
        tensors,bytes_,length=header(path)
        total+=bytes_;read+=length+8;entries+=len(tensors)
        if entries>MAX_TENSORS or read>128*1024*1024:raise ValueError("combined roster exceeds bound")
        for key in tensors:
            owners.setdefault(key,[]).append(name)
            if len(owners)>MAX_TENSORS:raise ValueError("total tensor names exceed bound")
    expected_total=meta.get("total_size")
    if expected_total is not None and (type(expected_total) is not int or expected_total<0):
        raise ValueError("total_size declaration unavailable")
    r={"missing_shards":sorted(wanted-actual),"extra_shards":sorted(actual-wanted),
       "missing_tensor_keys":sorted(m.keys()-owners.keys()),"extra_tensor_keys":sorted(owners.keys()-m.keys()),
       "duplicate_tensor_keys":sorted(k for k,v in owners.items() if len(v)!=1),
       "wrong_owner_keys":sorted(k for k,v in owners.items() if k in m and m[k] not in v),
       "declared_payload_bytes":total,"index_payload_bytes":expected_total,
       "tensor_keys":len(owners),"header_bytes_read":read,"payload_bytes_read":0}
    r["matches"]=not any(r[k] for k in ("missing_shards","extra_shards","missing_tensor_keys","extra_tensor_keys","duplicate_tensor_keys","wrong_owner_keys")) and (expected_total is None or total==expected_total)
    return r

def review_path(index,shards,pin):
    with Path(index).open("rb") as f:raw=f.read(LIMIT+1)
    return review(raw,shards,pin)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("index",type=Path)
    p.add_argument("--shard",type=Path,action="append",required=True)
    p.add_argument("--require-index-sha256",required=True);a=p.parse_args()
    try:
        r=review_path(a.index,a.shard,a.require_index_sha256)
    except (OSError,ValueError,KeyError,TypeError,RecursionError,OverflowError):
        print(json.dumps({"status":"unavailable"}));return 2
    print(json.dumps(r,sort_keys=True));return int(not r["matches"])

if __name__=="__main__":raise SystemExit(main())
