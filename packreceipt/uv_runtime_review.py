"""Compare an approved import-roster contract with saved uv preview metadata.

Read-only evidence, never imports packages or performs uv synchronization.
"""
import argparse
import hashlib
import json
import re
from pathlib import Path

LIMIT=2*1024*1024
NAME=re.compile(r"[A-Za-z0-9]+(?:[-_.][A-Za-z0-9]+)*\Z")

def canonical(name):
    if type(name) is not str or not NAME.fullmatch(name):
        raise ValueError("invalid distribution name")
    return re.sub(r"[-_.]+","-",name).lower()

def decode(raw):
    if type(raw) is not bytes or len(raw)>LIMIT:
        raise ValueError("bounded JSON bytes required")
    def pairs(p):
        d={}
        for k,v in p:
            if k in d:raise ValueError("duplicate JSON key")
            d[k]=v
        return d
    data=json.loads(raw,object_pairs_hook=pairs)
    if type(data) is not dict:raise ValueError("JSON object required")
    return data

def package(record):
    if type(record) is not dict or type(record.get("version")) is not str or not record["version"]:
        raise ValueError("package identity unavailable")
    return (canonical(record.get("name")),record["version"])

def review(contract, snapshot, pin):
    if hashlib.sha256(contract).hexdigest()!=pin:
        raise ValueError("approved contract digest mismatch")
    c=decode(contract);s=decode(snapshot)
    if c.get("schema")!="uv-runtime-roster-v1" or type(c.get("modules")) is not dict or not c["modules"]:
        raise ValueError("explicit module contract required")
    if s.get("schema")!={"version":"preview"}:
        raise ValueError("unsupported uv metadata schema")
    if type(s.get("environment")) is not dict:raise ValueError("environment inventory unavailable")
    installed=s["environment"].get("packages");resolution=s.get("resolution");modules=s.get("modules")
    if any(type(x) is not dict for x in (installed,resolution,modules)):
        raise ValueError("installed, resolution and module evidence required")
    if any(len(x)>8192 for x in (installed,resolution,modules,c["modules"])):
        raise ValueError("inventory exceeds bounds")
    approved={}
    for name,owners in c["modules"].items():
        if not name.isidentifier() or type(owners) is not list or not owners:
            raise ValueError("expected explicit top-level import and owners")
        values=[package(i) for i in owners]
        if len(values)!=len(set(values)):raise ValueError("duplicate approved owners")
        approved[name]=set(values)
    observed={k:package(v) for k,v in installed.items()}
    unmanaged=sorted([list(v) for k,v in observed.items() if k not in resolution])
    for k,v in observed.items():
        if k in resolution and package(resolution[k])!=v:
            raise ValueError("installed and resolved identity disagree")
    findings=[]
    for name,wanted in sorted(approved.items()):
        if name not in modules:
            findings.append({"module":name,"status":"missing","observed":[]});continue
        rec=modules[name]
        if type(rec) is not dict or type(rec.get("owners")) is not list or not rec["owners"]:
            raise ValueError("module owner evidence unavailable")
        ids=[]
        for owner in rec["owners"]:
            if type(owner) is not dict or type(owner.get("package_id")) is not str:
                raise ValueError("module owner ID unavailable")
            ids.append(owner["package_id"])
        if len(ids)!=len(set(ids)) or any(k not in observed for k in ids):
            raise ValueError("duplicated or unresolved owner")
        identities=[observed[k] for k in ids]
        status=("unmanaged" if any(k not in resolution for k in ids)
                else "match" if set(identities)==wanted and len(identities)==len(wanted)
                else "wrong_owners")
        findings.append({"module":name,"status":status,"observed":sorted([list(v) for v in identities])})
    return {"matches":not unmanaged and all(x["status"]=="match" for x in findings),
            "unmanaged_installed":unmanaged,"modules":findings,
            "scope":"saved metadata only; not actual import resolution or package-byte integrity"}

def review_path(approved,metadata,pin):
    def read(path):
        with Path(path).open("rb") as f:return f.read(LIMIT+1)
    return review(read(approved),read(metadata),pin)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("approved",type=Path);p.add_argument("metadata",type=Path)
    p.add_argument("--require-contract-sha256",required=True);a=p.parse_args()
    try:
        r=review_path(a.approved,a.metadata,a.require_contract_sha256)
    except (ValueError,OSError,RecursionError,OverflowError,TypeError) as e:
        print(json.dumps({"status":"unavailable","reason":"invalid or missing evidence"}))
        return 2
    print(json.dumps(r,sort_keys=True));return int(not r["matches"])

if __name__=="__main__":raise SystemExit(main())
