"""Review a public pinned Hugging Face checkpoint without reading tensor payloads."""
import argparse
import collections
import hashlib
import json
import math
import re
import urllib.request
import urllib.error
import sys

MAX_INDEX=1024*1024
MAX_TOTAL_METADATA=16*1024*1024
MAX_SHARDS=64
MAX_KEYS=100000
SHARD=re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,239}\.safetensors\Z")
MAX_HEADER=8*1024*1024

def unique(pairs):
    out={}
    for k,v in pairs:
        if k in out: raise ValueError("duplicate JSON key")
        out[k]=v
    return out

def ranged(root,name,start,end):
    request=urllib.request.Request(root+name,headers={"Range":f"bytes={start}-{end}","Accept-Encoding":"identity","User-Agent":"PackReceipt metadata study"})
    with urllib.request.urlopen(request,timeout=15) as response:
        match=re.fullmatch(rf"bytes {start}-{end}/([0-9]+)",response.headers.get("Content-Range",""))
        if response.status!=206 or not match or response.headers.get("Content-Encoding","identity")!="identity":
            raise ValueError("exact range unavailable; body not read")
        size=int(match.group(1)); expected=end-start+1
        if size<=end or response.headers.get("Content-Length") not in (None,str(expected)):
            raise ValueError("inconsistent range length; body not read")
        data=response.read(expected+1)
        if len(data)!=expected: raise ValueError("range size mismatch")
        return data,size

# Explicit byte-aligned subset, not the evolving complete native dtype enum.
WIDTHS = {"BOOL":1,"I8":1,"U8":1,"I16":2,"U16":2,"F16":2,"BF16":2,
          "I32":4,"U32":4,"F32":4,"I64":8,"U64":8,"F64":8}

def validate_tensor_span(field,start,end):
    dtype=field.get("dtype")
    shape=field.get("shape")
    if (not isinstance(dtype,str) or dtype not in WIDTHS or
            not isinstance(shape,list) or len(shape)>64 or
            any(type(dim) is not int or not 0<=dim<=2**63-1 for dim in shape)):
        raise ValueError("unsupported tensor span schema")
    if math.prod(shape)*WIDTHS[dtype] != end-start:
        raise ValueError("declared tensor shape and dtype do not match byte span")


def review(repo,revision,index_sha,*,require_tensor_span_schema=False):
    if (not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,95}/[A-Za-z0-9][A-Za-z0-9_.-]{0,95}",repo)
        or not re.fullmatch(r"[0-9a-f]{40}",revision)
        or not re.fullmatch(r"[0-9a-f]{64}",index_sha)):
        raise ValueError("explicit public model ID, commit and approved index SHA required")
    root=f"https://huggingface.co/{repo}/resolve/{revision}/"
    request=urllib.request.Request(root+"model.safetensors.index.json",headers={"Accept-Encoding":"identity","User-Agent":"PackReceipt metadata study"})
    with urllib.request.urlopen(request,timeout=15) as r:
        if r.status!=200 or r.headers.get("Content-Encoding","identity")!="identity":
            raise ValueError("index unavailable")
        raw=r.read(MAX_INDEX+1)
    if len(raw)>MAX_INDEX or hashlib.sha256(raw).hexdigest()!=index_sha:
        raise ValueError("index pin mismatch or oversized index")
    index=json.loads(raw,object_pairs_hook=unique)
    plan=collections.defaultdict(set)
    total_expected=index["metadata"]["total_size"]
    if type(total_expected) is not int or total_expected<0:raise ValueError("invalid declared total size")
    weights=index["weight_map"]
    if not isinstance(weights,dict) or not 1<=len(weights)<=MAX_KEYS:
        raise ValueError("unsupported weight map")
    for key,name in weights.items():
        if not key or not isinstance(name,str) or not SHARD.fullmatch(name):
            raise ValueError("unexpected shard filename")
        plan[name].add(key)
    if len(plan)>MAX_SHARDS or len({s.casefold() for s in plan})!=len(plan):
        raise ValueError("unsupported or ambiguous shard roster")
    rows=[]
    metadata_read=len(raw)
    for name,expected in sorted(plan.items()):
        if metadata_read+8>MAX_TOTAL_METADATA:raise ValueError("metadata budget exhausted")
        prefix,total=ranged(root,name,0,7)
        metadata_read+=8
        length=int.from_bytes(prefix,"little")
        if not 2<=length<=MAX_HEADER or 8+length>total:
            raise ValueError("unsupported header length")
        if metadata_read+length>MAX_TOTAL_METADATA:raise ValueError("metadata budget exhausted")
        header,total2=ranged(root,name,8,7+length)
        metadata_read+=length
        if total2!=total:raise ValueError("file length changed")
        obj=json.loads(header,object_pairs_hook=unique)
        if not isinstance(obj,dict):raise ValueError("expected metadata object")
        obj.pop("__metadata__",None)
        if len(obj)>MAX_KEYS:raise ValueError("too many tensor declarations")
        spans=[];dtypes=collections.Counter()
        for key,field in obj.items():
            start,end=field["data_offsets"]
            if type(start) is not int or type(end) is not int or not 0<=start<=end:
                raise ValueError("unsupported offset")
            if require_tensor_span_schema:validate_tensor_span(field,start,end)
            spans.append((start,end));dtypes[field["dtype"]]+=1
        cursor=0
        for start,end in sorted(spans):
            if start!=cursor:raise ValueError("gap or overlap in offsets")
            cursor=end
        if 8+length+cursor!=total:raise ValueError("header-declared data size mismatch")
        rows.append({"shard":name,"header_bytes":length,"file_bytes":total,
                     "tensor_count":len(obj),"dtypes":dict(dtypes),
                     "header_sha256":hashlib.sha256(header).hexdigest(),
                     "missing":len(expected-obj.keys()),"unexpected":len(obj.keys()-expected),
                     "declared_payload_bytes":cursor})
    payload=sum(r["declared_payload_bytes"] for r in rows)
    out={"scope":"public_index_and_remote_header_metadata_only",
         "index_bytes":len(raw),"index_sha256":index_sha,"repo":repo,"revision":revision,
         "rows":rows,"metadata_bytes_read":len(raw)+sum(8+r["header_bytes"] for r in rows),
         "declared_payload_bytes":payload,"index_total_size_matches":payload==total_expected,
         "all_rosters_match":all(not r["missing"] and not r["unexpected"] for r in rows)}
    if require_tensor_span_schema:out['tensor_span_schema_verified']=True
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repo",required=True)
    p.add_argument("--revision",required=True)
    p.add_argument("--index-sha256",required=True)
    p.add_argument('--require-tensor-span-schema',action='store_true',
                   help='require exact shape/dtype byte-span consistency for supported byte-aligned dtypes')
    a=p.parse_args()
    out=review(a.repo,a.revision,a.index_sha256,require_tensor_span_schema=a.require_tensor_span_schema)
    print(json.dumps(out,indent=2))
    return 0 if out["all_rosters_match"] and out["index_total_size_matches"] else 1

if __name__=="__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, TypeError, KeyError, AttributeError, RecursionError) as exc:
        print("remote metadata review unavailable: "+type(exc).__name__, file=sys.stderr)
        raise SystemExit(2)
