"""Read only public, pinned Qwen shard headers; reject ignored HTTP ranges."""
import collections
import hashlib
import json
import re
import urllib.request
import urllib.error
import sys

ROOT="https://huggingface.co/Qwen/Qwen2.5-7B-Instruct/resolve/a09a35458c702b33eeacc393d103063234e8bc28/"
INDEX_SHA="624bf7c47cd12468fdc16e38a47cf4f19e0415b859a223ba3c027eed2f0e1028"
MAX_HEADER=8*1024*1024

def unique(pairs):
    out={}
    for k,v in pairs:
        if k in out: raise ValueError("duplicate JSON key")
        out[k]=v
    return out

def ranged(name,start,end):
    request=urllib.request.Request(ROOT+name,headers={"Range":f"bytes={start}-{end}","Accept-Encoding":"identity","User-Agent":"PackReceipt metadata study"})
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

def main():
    with urllib.request.urlopen(ROOT+"model.safetensors.index.json",timeout=15) as r:
        raw=r.read(1024*1024+1)
    if hashlib.sha256(raw).hexdigest()!=INDEX_SHA:raise ValueError("index pin mismatch")
    index=json.loads(raw,object_pairs_hook=unique)
    plan=collections.defaultdict(set)
    for key,name in index["weight_map"].items():
        if not re.fullmatch(r"model-[0-9]{5}-of-[0-9]{5}\.safetensors",name):
            raise ValueError("unexpected shard filename")
        plan[name].add(key)
    rows=[]
    for name,expected in sorted(plan.items()):
        prefix,total=ranged(name,0,7)
        length=int.from_bytes(prefix,"little")
        if not 2<=length<=MAX_HEADER or 8+length>total:
            raise ValueError("unsupported header length")
        header,total2=ranged(name,8,7+length)
        if total2!=total:raise ValueError("file length changed")
        obj=json.loads(header,object_pairs_hook=unique)
        metadata=obj.pop("__metadata__",None)
        spans=[];dtypes=collections.Counter()
        for key,field in obj.items():
            start,end=field["data_offsets"]
            if type(start) is not int or type(end) is not int or not 0<=start<=end:
                raise ValueError("unsupported offset")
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
         "index_bytes":len(raw),"index_sha256":INDEX_SHA,
         "rows":rows,"metadata_bytes_read":len(raw)+sum(8+r["header_bytes"] for r in rows),
         "declared_payload_bytes":payload,"index_total_size_matches":payload==index["metadata"]["total_size"],
         "all_rosters_match":all(not r["missing"] and not r["unexpected"] for r in rows)}
    print(json.dumps(out,indent=2))
    return 0 if out["all_rosters_match"] and out["index_total_size_matches"] else 1

if __name__=="__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, TypeError, KeyError, RecursionError) as exc:
        print("remote metadata review unavailable: "+type(exc).__name__, file=sys.stderr)
        raise SystemExit(2)
