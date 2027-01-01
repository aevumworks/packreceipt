"""Read-only notebook evidence matching for explicit, trusted dependency plans."""
import argparse
import hashlib
import json
from pathlib import Path
import re

MAX_BYTES=32*1024*1024
def digest(value):
    return hashlib.sha256(json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()
def is_digest(value):
    return isinstance(value,str) and re.fullmatch(r"[a-f0-9]{64}",value) is not None
def read_json(path):
    def unique(pairs):
        result={}
        for key,value in pairs:
            if key in result: raise ValueError("duplicate JSON member")
            result[key]=value
        return result
    with Path(path).open("rb") as f: raw=f.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES: raise ValueError("JSON exceeds size bound")
    return json.loads(raw.decode("utf-8"),object_pairs_hook=unique,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError("non-finite JSON")))

def current(notebook, plan):
    if not isinstance(notebook,dict) or notebook.get("nbformat")!=4 or not isinstance(notebook.get("cells"),list):
        raise ValueError("expected notebook format 4")
    if not isinstance(plan,dict): raise ValueError("expected explicit dependency plan object")
    context=plan.get("context_sha256")
    cells=plan.get("cells")
    if not is_digest(context) or not isinstance(cells,list): raise ValueError("explicit context and cell plan required")
    rows=[]
    ids=set()
    for raw in notebook["cells"]:
        if not isinstance(raw,dict) or raw.get("cell_type") not in ("code","markdown","raw"):
            raise ValueError("invalid notebook cell")
        if raw["cell_type"]!="code": continue
        name=raw.get("id")
        if not isinstance(name,str) or not name or name in ids: raise ValueError("missing or duplicate code cell ID")
        ids.add(name)
        source=raw.get("source")
        if isinstance(source,list) and all(isinstance(x,str) for x in source): source="".join(source)
        if not isinstance(source,str) or not isinstance(raw.get("outputs"),list): raise ValueError("invalid cell source or outputs")
        rows.append((name,source,raw["outputs"]))
    if not rows or len(rows)!=len(cells): raise ValueError("empty or different code-cell roster")
    result={}
    for (name,source,outputs),decl in zip(rows,cells):
        if not isinstance(decl,dict) or decl.get("id")!=name: raise ValueError("code-cell order differs from plan")
        deps=decl.get("depends_on")
        if not isinstance(deps,list) or not all(isinstance(x,str) and x in result for x in deps) or len(deps)!=len(set(deps)):
            raise ValueError("dependencies must be distinct, explicitly declared earlier code cell IDs")
        result[name]={"input_sha256":digest(["notebook-input-v1",context,name,source,[(d,result[d]["input_sha256"]) for d in deps]]),
                      "output_sha256":digest(outputs)}
    return result

def review(notebook,plan,receipts):
    expected=current(notebook,plan)
    if not isinstance(receipts,dict) or set(receipts)-set(expected): raise ValueError("unrecognized receipt ID")
    result=[]
    statuses={}
    for decl,(name,now) in zip(plan["cells"],expected.items()):
        old=receipts.get(name)
        if name not in receipts: status="missing"
        elif not isinstance(old,dict) or set(old)!=set(now) or not all(is_digest(v) for v in old.values()):
            raise ValueError("malformed captured receipt")
        elif old["input_sha256"]!=now["input_sha256"]: status="input_changed"
        elif old["output_sha256"]!=now["output_sha256"]: status="output_changed"
        elif any(statuses[d]!="match" for d in decl["depends_on"]): status="upstream_unverified"
        else: status="match"
        statuses[name]=status
        result.append({"id":name,"status":status})
    return {"schema":"notebook-receipt-v1","matches":all(x["status"]=="match" for x in result),"cells":result}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("notebook","plan","receipts"): p.add_argument(name,type=Path)
    a=p.parse_args()
    try: result=review(read_json(a.notebook),read_json(a.plan),read_json(a.receipts))
    except (ValueError,TypeError,AttributeError,OSError,UnicodeError,RecursionError) as e: p.error(str(e))
    print(json.dumps(result,ensure_ascii=False,indent=2))
    return 0 if result["matches"] else 1
if __name__=="__main__": raise SystemExit(main())
