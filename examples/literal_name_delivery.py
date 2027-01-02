"""Read-only flat-folder acceptance of explicit literal prefix/suffix rules."""
import argparse,hashlib,json
from pathlib import Path
MAX_FILES=256
MAX_TOTAL=64*1024*1024

def literal(v):
    if not isinstance(v,str) or len(v)>512 or any(c in v for c in ("/","\\","\0","\n","\r")):
        raise ValueError("literal basename component required")
    return v

def transform(name,rules):
    if not isinstance(rules,list) or len(rules)>16:raise ValueError("bounded rule roster required")
    name=literal(name)
    for rule in rules:
        if not isinstance(rule,str):raise ValueError("rule string required")
        kind,eq,value=rule.partition("=")
        if not eq or kind not in ("prefix","suffix"):raise ValueError("only literal prefix/suffix rules supported")
        value=literal(value)
        name=value+name if kind=="prefix" else name+value
    if not name or name in (".","..") or len(name)>512:raise ValueError("invalid transformed basename")
    return name

def inventory(root):
    root=Path(root)
    if root.is_symlink() or not root.is_dir():raise ValueError("ordinary local directory required")
    out={};total=0
    for p in root.iterdir():
        if len(out)>=MAX_FILES or p.is_symlink() or not p.is_file():raise ValueError("bounded flat regular-file folder required")
        literal(p.name)
        h=hashlib.sha256()
        with p.open("rb") as f:
            while True:
                chunk=f.read(65536)
                if not chunk:break
                total+=len(chunk)
                if total>MAX_TOTAL:raise ValueError("folder byte budget exceeded")
                h.update(chunk)
        out[p.name]=h.hexdigest()
    return out

def review(source,delivered,rules):
    transform("example",rules)  # validate even when the source is empty
    source=inventory(source);actual=inventory(delivered);expected={}
    for name,digest in source.items():
        target=transform(name,rules)
        if target in expected:raise ValueError("ambiguous transformed target")
        expected[target]=digest
    missing=sorted(expected.keys()-actual.keys());extra=sorted(actual.keys()-expected.keys())
    changed=sorted(k for k in expected.keys()&actual.keys() if expected[k]!=actual[k])
    return {"matches":not(missing or extra or changed),"expected_count":len(expected),"actual_count":len(actual),
            "missing":missing,"unexpected":extra,"content_differs":changed}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("source",type=Path);p.add_argument("delivered",type=Path);p.add_argument("--rule",action="append",default=[]);a=p.parse_args()
    try:r=review(a.source,a.delivered,a.rule)
    except (ValueError,OSError,TypeError) as e:print(json.dumps({"error":str(e)}));return 2
    print(json.dumps(r,ensure_ascii=False,indent=2));return int(not r["matches"])
if __name__=="__main__":raise SystemExit(main())
