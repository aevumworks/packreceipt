"""Compare Git source locators and object IDs in an approved uv lock roster."""
import argparse
import hashlib
import json
import re
from pathlib import Path


def canonical(name):
    if not isinstance(name,str) or not re.fullmatch(r"[A-Za-z0-9][-_.A-Za-z0-9]*",name):
        raise ValueError("package name")
    return re.sub(r"[-_.]+","-",name).lower()


def read(path):
    with path.open("rb") as f: raw=f.read(1024*1024+1)
    if not 0<len(raw)<=1024*1024: raise ValueError("bounded input")
    return raw


def approve(plan):
    if not isinstance(plan,dict) or not plan or len(plan)>256:
        raise ValueError("nonempty Git roster")
    out={}
    for name,row in plan.items():
        cname=canonical(name)
        if cname in out or not isinstance(row,dict) or set(row)!={"locator","object_format","revision"}:
            raise ValueError("duplicate name or contract shape")
        loc,fmt,rev=row["locator"],row["object_format"],row["revision"]
        if not isinstance(loc,str) or not loc.startswith("file:") or "#" in loc or not loc.isascii():
            raise ValueError("explicit local file URI required")
        length={"sha1":40,"sha256":64}.get(fmt)
        if length is None or not isinstance(rev,str) or not re.fullmatch(f"[0-9a-f]{{{length}}}",rev):
            raise ValueError("declared object format and full revision must agree")
        out[cname]=loc+"#"+rev
    return out


def review(plan,raw):
    import tomllib
    wanted=approve(plan)
    lock=tomllib.loads(raw.decode("utf-8"))
    packages=lock.get("package")
    if not isinstance(packages,list) or len(packages)>4096:
        raise ValueError("bounded uv package list")
    found={}
    for package in packages:
        if not isinstance(package,dict):raise ValueError("package entry")
        source=package.get("source",{})
        if not isinstance(source,dict):
            raise ValueError("package source")
        if "git" not in source:continue
        name=canonical(package["name"])
        if name in found or set(source)!={"git"} or not isinstance(source["git"],str):
            raise ValueError("ambiguous Git entry")
        found[name]=source["git"]
    return {"matched":wanted==found,
            "missing":sorted(wanted.keys()-found.keys()),
            "unexpected":sorted(found.keys()-wanted.keys()),
            "source_or_revision_changed":sorted(k for k in wanted.keys()&found.keys() if wanted[k]!=found[k])}


def unique(pairs):
    out={}
    for k,v in pairs:
        if k in out:raise ValueError("duplicate JSON key")
        out[k]=v
    return out


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("approved",type=Path)
    p.add_argument("lock",type=Path)
    p.add_argument("--plan-sha256",required=True)
    a=p.parse_args()
    try:
        raw=read(a.approved)
        if hashlib.sha256(raw).hexdigest()!=a.plan_sha256:raise ValueError("approved digest")
        result=review(json.loads(raw,object_pairs_hook=unique),read(a.lock))
    except (ValueError,OSError,TypeError,KeyError,ImportError):
        p.exit(2,"invalid or unavailable Git lock evidence\n")
    print(json.dumps(result,sort_keys=True))
    return int(not result["matched"])


if __name__=="__main__":
    raise SystemExit(main())
