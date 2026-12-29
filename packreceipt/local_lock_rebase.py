"""Rebase a narrow already-approved local-only lock to a new workspace location."""
import argparse
import json
import os
from pathlib import Path
from .local_lock_review import local_root,ordinary,read,roster,sha,MAX_LOCK

def rebase(root,source,destination,pin):
    try:
        import tomllib
    except ImportError as error:
        raise ValueError("local lock rebase requires Python 3.11+") from error
    root,source=local_root(root,source)
    data=read(source,MAX_LOCK)
    if sha(data)!=pin:raise ValueError("approved source lock pin")
    admitted=roster(root,source,data)
    target=Path(destination).absolute()
    parent=ordinary(target.parent,True)
    if not parent.is_relative_to(root) or target.name!="pylock.toml":
        raise ValueError("new pylock.toml inside workspace required")
    target=parent/target.name
    if target.exists() or target.is_symlink():raise ValueError("candidate already exists")
    for row in admitted.values():
        if target.is_relative_to(root/row["path"]):
            raise ValueError("candidate must be outside approved source trees")
    lines=['lock-version = "1.0"','created-by = "packreceipt-rebase"']
    for name,row in sorted(admitted.items()):
        relative=Path(os.path.relpath(root/row["path"],parent)).as_posix()
        if any(ord(c)<32 or ord(c)==127 or 0xD800<=ord(c)<=0xDFFF for c in relative):
            raise ValueError("unsupported path codepoint")
        lines+=["","[[packages]]","name = "+json.dumps(name,ensure_ascii=False),
                "[packages.directory]","path = "+json.dumps(relative,ensure_ascii=False),
                "editable = "+str(row["editable"]).lower()]
    candidate=("\n".join(lines)+"\n").encode("utf8")
    if len(candidate)>MAX_LOCK or roster(root,target,candidate)!=admitted or read(source,MAX_LOCK)!=data:
        raise ValueError("candidate roster or source pin mismatch")
    with target.open("xb") as f:f.write(candidate)
    if read(target,MAX_LOCK)!=candidate or read(source,MAX_LOCK)!=data:raise ValueError("candidate readback mismatch")
    return {"candidate_sha256":sha(candidate),"original_sha256":pin,"packages":len(admitted),
            "matched_locations":True,"source_payloads_checked":False,"installation_authorized":False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("root",type=Path);p.add_argument("source",type=Path);p.add_argument("destination",type=Path);p.add_argument("--require-lock-sha256",required=True);a=p.parse_args()
    try:r=rebase(a.root,a.source,a.destination,a.require_lock_sha256)
    except (ValueError,OSError,TypeError,UnicodeError,RecursionError):p.exit(2,"local lock candidate unavailable; inspect any new candidate\n")
    print(json.dumps(r,sort_keys=True));return 0
if __name__=="__main__":raise SystemExit(main())
