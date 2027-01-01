"""Read-only combined research-delivery check with independently pinned inputs."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import types

from packreceipt.core import scan, compare, validate_manifest

CUE_SHA="b36ff0fc9b408e99dc01d130d687f2a54c59a77f826ca07b03bd69f0c02889b3"
RANK_SHA="f93880934067ba2226a14d7a99a9ef00e922899843a2bf0aefe805753da5db16"
CUE_SOURCE=Path(__file__).resolve().parent/"research_sources"/"notebook_receipt.py"
RANK_SOURCE=Path(__file__).resolve().parent/"research_sources"/"resample_block_receipt.py"
REQUIRED={"notebook.ipynb","samples.json","result.json"}

def sha(raw): return hashlib.sha256(raw).hexdigest()

def bounded(path,limit):
    with Path(path).open("rb") as f: data=f.read(limit+1)
    if len(data)>limit: raise ValueError("input exceeds byte bound")
    return data

def parse(raw):
    def unique(pairs):
        out={}
        for k,v in pairs:
            if k in out: raise ValueError("duplicate JSON member")
            out[k]=v
        return out
    def invalid(_): raise ValueError("nonfinite JSON")
    return json.loads(raw.decode("utf-8"),object_pairs_hook=unique,parse_constant=invalid)

def pinned_module(path,pin,name):
    # Only exact, separately reviewed companion source bytes execute.
    raw=bounded(path,128*1024)
    if sha(raw)!=pin: raise ValueError("companion module does not match pinned source")
    module=types.ModuleType(name)
    exec(compile(raw,name,"exec"),module.__dict__)
    return module

def verify(contract_bytes,pin,root,cue,rank):
    if not isinstance(pin,str) or not re.fullmatch(r"[0-9a-f]{64}",pin) or sha(contract_bytes)!=pin:
        raise ValueError("approved contract SHA-256 mismatch")
    contract=parse(contract_bytes)
    if not isinstance(contract,dict) or set(contract)!={"manifest","notebook_plan","notebook_receipts","draw_plan"}:
        raise ValueError("explicit research contract required")
    approved=validate_manifest(contract["manifest"])
    actual=scan(Path(root),"candidate")
    evidence={row["path"]:row for row in actual["files"]}
    def read(name,limit):
        if name not in evidence:return None
        raw=bounded(Path(root)/name,limit)
        if len(raw)!=evidence[name]["size"] or sha(raw)!=evidence[name]["sha256"]:
            raise ValueError("candidate changed after scan")
        return parse(raw)
    nb=read("notebook.ipynb",32*1024*1024)
    draws=read("samples.json",4*1024*1024)
    nb_result=None if nb is None else cue.review(nb,contract["notebook_plan"],contract["notebook_receipts"])
    draw_result=None if draws is None else rank.review(contract["draw_plan"],draws)
    gates={
        "approved_roster":{row["path"] for row in approved["files"]}==REQUIRED,
        "received_roster":set(evidence)==REQUIRED,
        "delivery_matches":compare(approved,actual)["matches"],
        "notebook_evidence_matches":nb_result is not None and nb_result["matches"],
        "draw_blocks_distinct":draw_result is not None and draw_result["all_declared_blocks_distinct"],
    }
    # A second scan prevents ordinary file changes during semantic reads
    # from being confused with the initial quiet-folder observation.
    if not compare(actual,scan(Path(root),"candidate"))["matches"]:
        raise ValueError("candidate changed during review")
    return {"schema":"research-delivery-gate-v1","accepted":all(gates.values()),"gates":gates,
            "notebook":nb_result,"draw_blocks":draw_result}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("contract",type=Path);p.add_argument("candidate",type=Path)
    p.add_argument("--require-contract-sha256",required=True)
    p.add_argument("--cue-source",type=Path,default=CUE_SOURCE)
    p.add_argument("--rank-source",type=Path,default=RANK_SOURCE)
    a=p.parse_args()
    try:
        cue=pinned_module(a.cue_source,CUE_SHA,"pinned_notebook_receipt")
        rank=pinned_module(a.rank_source,RANK_SHA,"pinned_resample_receipt")
        result=verify(bounded(a.contract,32*1024*1024),a.require_contract_sha256,a.candidate,cue,rank)
    except (ValueError,TypeError,AttributeError,OSError,RecursionError,KeyError) as e:p.error(str(e))
    print(json.dumps(result,ensure_ascii=False,indent=2))
    return 0 if result["accepted"] else 1
if __name__=="__main__":raise SystemExit(main())
