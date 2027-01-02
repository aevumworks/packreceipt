"""Verify a ZIP against an explicit approved Git export plan, not a guessed attributes parser."""
import argparse,hashlib,json,subprocess
from pathlib import Path
from zipfile import BadZipFile
from zlib import error as CompressionError
from packreceipt.core import SCHEMA,ReceiptError,validate_manifest
from examples.git_tree_zip_review import tree_inventory
from examples.zip_manifest_review import compare,MAX_BYTES,MAX_MEMBER

MARKER=b"$Format:%H$"

def compile_plan(repo,plan):
    if type(plan) is not dict or set(plan)!={"commit","actions"} or type(plan["commit"]) is not str or type(plan["actions"]) is not dict:
        raise ReceiptError("explicit complete export action roster required")
    commit=plan["commit"];actions=plan["actions"];raw,executables=tree_inventory(repo,commit)
    if set(actions)!={r["path"] for r in raw["files"]} or any(type(a) is not str or a not in ("copy","omit","subst-full-commit") for a in actions.values()):
        raise ReceiptError("every ordinary tree path needs an approved action")
    output=[];total=0
    for r in raw["files"]:
        path=r["path"];action=actions[path]
        if action=="omit":continue
        if action=="copy":row=r
        else:
            data=subprocess.check_output(["git","-C",str(repo),"cat-file","blob",commit+":"+path],timeout=30)
            if len(data)!=r["size"] or hashlib.sha256(data).hexdigest()!=r["sha256"]:
                raise ReceiptError("source blob mismatch")
            if MARKER not in data:raise ReceiptError("approved substitution marker missing")
            converted=data.replace(MARKER,commit.encode("ascii"))
            if b"$Format:" in converted:raise ReceiptError("unsupported residual substitution format")
            row=dict(path=path,size=len(converted),sha256=hashlib.sha256(converted).hexdigest())
        total+=row["size"]
        if row["size"]>MAX_MEMBER or total>MAX_BYTES:raise ReceiptError("export budget")
        output.append(row)
    manifest=validate_manifest(dict(schema=SCHEMA,algorithm="sha256",label=commit,files=output))
    return manifest,executables&{r["path"] for r in output}

def load(path,pin):
    with Path(path).open("rb") as f:b=f.read(4*1024*1024+1)
    if len(b)>4*1024*1024 or hashlib.sha256(b).hexdigest()!=pin:raise ReceiptError("plan pin")
    def unique(items):
        d={}
        for k,v in items:
            if k in d:raise ReceiptError("duplicate plan key")
            d[k]=v
        return d
    return json.loads(b,object_pairs_hook=unique)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("repository",type=Path);p.add_argument("plan",type=Path);p.add_argument("archive",type=Path);p.add_argument("--sha256",required=True)
    p.add_argument("--strip-prefix");p.add_argument("--require-executables",action="store_true");a=p.parse_args()
    try:
        plan=load(a.plan,a.sha256);manifest,executables=compile_plan(a.repository,plan)
        r=compare(manifest,a.archive,strip_prefix=a.strip_prefix,required_executables=executables if a.require_executables else None)
    except (OSError,ValueError,TypeError,KeyError,RuntimeError,BadZipFile,EOFError,CompressionError,subprocess.SubprocessError):
        print(json.dumps({"matched":False,"error":"invalid or unavailable evidence"}));return 2
    print(json.dumps({"approved_commit":plan["commit"],**r}));return int(not r["matched"])
if __name__=="__main__":raise SystemExit(main())
