"""Read-only explicit Node 24 / opt-in esbuild browser export receipt."""
import argparse
import gzip
import hashlib
import io
import json
from pathlib import Path
import re
import sys
import tarfile
from zlib import error as CompressionError

from packreceipt.core import validate_path

LIMIT = 32 * 1024 * 1024
ABSENT = object()
CONDITIONS = {"default", "node", "import", "require", "types"}


def unique(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise ValueError("duplicate JSON member")
        out[key] = value
    return out


def bad_constant(_):
    raise ValueError("nonfinite JSON")


def parse(data):
    return json.loads(data.decode("utf-8"), object_pairs_hook=unique, parse_constant=bad_constant)


def relative(path):
    if not isinstance(path,str) or not re.fullmatch(r"[A-Za-z0-9_.@/-]{1,512}",path):
        raise ValueError("unsupported path spelling")
    validate_path(path)
    if "node_modules" in path.split("/"):
        raise ValueError("node_modules target out of scope")
    return path


def subpath(path):
    if path == ".":
        return path
    if not isinstance(path,str) or not path.startswith("./"):
        raise ValueError("explicit export subpath required")
    relative(path[2:])
    return path


def validate_node(value, depth=0, *, browser=False):
    if depth>12:
        raise ValueError("condition depth budget")
    if value is None:
        return
    if isinstance(value,str):
        if not value.startswith("./"):
            raise ValueError("local export target required")
        relative(value[2:])
        return
    if not isinstance(value,dict) or not value or set(value)-(CONDITIONS | ({"browser"} if browser else set())):
        raise ValueError("unsupported export condition map")
    for child in value.values():
        validate_node(child,depth+1,browser=browser)


def export_map(value, *, browser=False):
    if isinstance(value,dict) and any(k.startswith(".") for k in value):
        if not value or len(value)>128:
            raise ValueError("export subpath budget")
        for k,v in value.items():
            subpath(k);validate_node(v,browser=browser)
        return value
    validate_node(value,browser=browser)
    return {".":value}


def choose(value, mode):
    if isinstance(value,str):
        return value[2:]
    if value is None:
        return None
    active = ({"default","browser","import"} if mode=="browser-import"
              else {"default","node",mode})
    # Condition object insertion order is part of Node resolution.
    for key, child in value.items():
        if key in active:
            selected = choose(child,mode)
            if selected is not ABSENT:
                return selected
    return ABSENT


def bounded(path, limit):
    with Path(path).open("rb") as f:
        data=f.read(limit+1)
    if not data or len(data)>limit:
        raise ValueError("byte budget")
    return data


def inspect(archive_path, contract):
    if not isinstance(contract,dict) or set(contract)!={"package","targets"}:
        raise ValueError("approved contract shape")
    name=contract["package"]
    if not isinstance(name,str) or not re.fullmatch(r"(?:@[a-z0-9_.-]+/)?[a-z0-9][a-z0-9_.-]{0,213}",name):
        raise ValueError("package name outside scope")
    targets=contract["targets"]
    if not isinstance(targets,list) or not 1<=len(targets)<=128:
        raise ValueError("approved targets budget")
    seen=set()
    for row in targets:
        if not isinstance(row,dict) or set(row)!={"subpath","mode","path","sha256"}:
            raise ValueError("approved target shape")
        key=(subpath(row["subpath"]),row["mode"])
        if row["mode"] not in ("import","require","browser-import") or key in seen:
            raise ValueError("unsupported mode or duplicate target")
        seen.add(key);relative(row["path"])
        if not isinstance(row["sha256"],str) or not re.fullmatch("[0-9a-f]{64}",row["sha256"]):
            raise ValueError("approved hash shape")

    compressed=bounded(archive_path,LIMIT)
    with gzip.GzipFile(fileobj=io.BytesIO(compressed)) as g:
        raw=g.read(LIMIT+1)
    if len(raw)>LIMIT:
        raise ValueError("decompressed budget")
    with tarfile.open(fileobj=io.BytesIO(raw),mode="r:") as ar:
        members={};dirs=set();names=set();folded=set()
        for m in ar:
            if len(names)>=4096 or m.name in names or m.name.casefold() in folded or m.sparse is not None:
                raise ValueError("member budget or duplicate")
            names.add(m.name);folded.add(m.name.casefold())
            if m.name=="package" and m.isdir() and m.size==0:
                continue
            if not m.name.startswith("package/"):
                raise ValueError("expected npm package root")
            path=relative(m.name[len("package/"):])
            if m.isdir() and m.size==0:
                dirs.add(path)
            elif m.type in (tarfile.REGTYPE,tarfile.AREGTYPE) and 0<=m.size<=LIMIT:
                members[path]=m
            else:
                raise ValueError("nonordinary archive member")
        tail=raw[ar.offset:]
        if len(tail)<1024 or len(tail)%512 or any(tail):
            raise ValueError("single tar termination required")
        if any(parent in members for name in members.keys()|dirs
               for parent in ["/".join(name.split("/")[:i]) for i in range(1,len(name.split("/")))]):
            raise ValueError("file directory conflict")
        if "package.json" not in members or members["package.json"].size>256*1024:
            raise ValueError("package.json unavailable")
        def read_file(path):
            m=members[path]
            with ar.extractfile(m) as f:
                data=f.read(LIMIT+1)
            if len(data)!=m.size:
                raise ValueError("member length mismatch")
            return data
        data=parse(read_file("package.json"))
        if not isinstance(data,dict) or "exports" not in data:
            raise ValueError("explicit exports required")
        browser=any(row["mode"]=="browser-import" for row in targets)
        if browser and "browser" in data:
            raise ValueError("legacy browser field mappings outside the browser export subset")
        mapping=export_map(data["exports"],browser=browser)
        rows=[]
        for want in targets:
            actual=choose(mapping[want["subpath"]],want["mode"]) if want["subpath"] in mapping else ABSENT
            present=isinstance(actual,str) and actual in members
            actual_sha=hashlib.sha256(read_file(actual)).hexdigest() if present else None
            rows.append({"subpath":want["subpath"],"mode":want["mode"],
                         "selected_path":actual if isinstance(actual,str) else None,
                         "declared":actual is not ABSENT,"present":present,
                         "path_matches":actual==want["path"],"sha256_matches":actual_sha==want["sha256"],
                         "matched":present and actual==want["path"] and actual_sha==want["sha256"]})
    package_matches=data.get("name")==name
    return {"matched":package_matches and all(row["matched"] for row in rows),
            "package_matches":package_matches,"artifact_sha256":hashlib.sha256(compressed).hexdigest(),"targets":rows}


def run(archive, contract, expected_contract_sha256=None):
    try:
        raw=bounded(contract,128*1024)
        digest=hashlib.sha256(raw).hexdigest()
        if expected_contract_sha256 is not None and digest!=expected_contract_sha256:
            raise ValueError("approved contract hash mismatch")
        r=inspect(archive,parse(raw))
        r["contract_sha256"]=digest
    except (OSError,ValueError,TypeError,KeyError,RuntimeError,EOFError,tarfile.TarError,CompressionError,RecursionError):
        print("npm export evidence unavailable",file=sys.stderr)
        return 2
    print(json.dumps(r,sort_keys=True))
    return int(not r["matched"])


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive",type=Path);p.add_argument("contract",type=Path)
    p.add_argument("--require-contract-sha256",help="independently approved exact contract bytes")
    a=p.parse_args()
    return run(a.archive,a.contract,a.require_contract_sha256)


if __name__=="__main__":
    raise SystemExit(main())
