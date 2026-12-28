"""Check numbered, nonempty GGUF v3 shards, optionally against independent file identities."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re

from .gguf_header_review import inspect_stream

NAME = re.compile(r"(.+)-(\d{5})-of-(\d{5})\.gguf\Z")
PIN = re.compile(r"[0-9a-f]{64}\Z")


def review(first, approved=None):
    first = Path(first)
    match = NAME.fullmatch(first.name)
    if not match or match[2] != "00001":
        raise ValueError("start with the numbered first shard")
    stem, count = match[1], int(match[3])
    if not 2 <= count <= 1024:
        raise ValueError("unsupported shard count")
    names = [f"{stem}-{i:05d}-of-{count:05d}.gguf" for i in range(1, count+1)]
    if approved is not None:
        if not isinstance(approved,dict) or set(approved) != set(names):
            raise ValueError("approved roster must name every shard exactly once")
        if any(not isinstance(x,str) or not PIN.fullmatch(x) for x in approved.values()):
            raise ValueError("approved roster values must be lowercase SHA256")
    tensors = set()
    rows=[]; errors=[]; identity_errors=[]
    total=None
    for i,name in enumerate(names):
        try:
            with (first.parent/name).open("rb") as stream:
                before=os.fstat(stream.fileno())
                r=inspect_stream(stream,before.st_size,before.st_size)
                m=r["metadata"]
                if (m.get("split.no"),m.get("split.count")) != (i,count):
                    raise ValueError("filename/index/count mismatch")
                declared=m.get("split.tensors.count")
                if type(declared) is not int or declared < 1:
                    raise ValueError("missing or invalid family tensor count")
                if total is not None and total!=declared:
                    raise ValueError("family tensor count disagrees")
                total=declared
                current={x["name"] for x in r["tensor_declarations"]}
                if tensors & current:
                    raise ValueError("duplicate tensor name across shards")
                tensors.update(current)
                row={"name":name,"size":before.st_size,"header_sha256":r["header_sha256"],"tensors":len(current)}
                if approved is not None:
                    stream.seek(0)
                    digest=hashlib.sha256()
                    for block in iter(lambda:stream.read(1024*1024),b""):
                        digest.update(block)
                    row["sha256"]=digest.hexdigest()
                    if row["sha256"]!=approved[name]:
                        identity_errors.append(name)
                after=os.fstat(stream.fileno())
                if (before.st_size,before.st_mtime_ns)!=(after.st_size,after.st_mtime_ns):
                    raise ValueError("file changed during review")
                rows.append(row)
        except (OSError,ValueError,TypeError,OverflowError) as exc:
            errors.append({"name":name,"error":str(exc)})
    if total!=len(tensors):
        errors.append({"error":"family tensor total mismatch"})
    structural_ok=not errors
    identity_ok=None if approved is None else structural_ok and not identity_errors
    return {"structure_ok":structural_ok,"identity_ok":identity_ok,"errors":errors,
            "identity_mismatches":identity_errors,"shards":rows,"tensor_count":len(tensors)}


def add_arguments(p):
    p.add_argument("first",type=Path)
    p.add_argument("--approved",type=Path,help="Independent JSON object mapping exact filenames to SHA256")


def run_args(a):
    try:
        approved=None
        if a.approved is not None:
            def unique(pairs):
                out={}
                for k,v in pairs:
                    if k in out:
                        raise ValueError("duplicate approved roster key")
                    out[k]=v
                return out
            approved=json.loads(a.approved.read_text(encoding="utf-8"),object_pairs_hook=unique)
            if not isinstance(approved,dict):
                raise ValueError("approved roster must be an object")
        r=review(a.first,approved)
    except (OSError, ValueError, TypeError, OverflowError) as exc:
        print(json.dumps({"error":str(exc)}))
        return 2
    print(json.dumps(r,indent=2,sort_keys=True))
    return 0 if r["structure_ok"] and r["identity_ok"] is not False else 1


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    add_arguments(p)
    return run_args(p.parse_args(argv))


if __name__=="__main__":
    raise SystemExit(main())
