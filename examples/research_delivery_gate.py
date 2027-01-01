"""Read-only combined research-delivery check with independently pinned inputs."""
import argparse
import hashlib
from html import escape
from decimal import Decimal, InvalidOperation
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

def parse(raw,exact=False):
    def unique(pairs):
        out={}
        for k,v in pairs:
            if k in out: raise ValueError("duplicate JSON member")
            out[k]=v
        return out
    def invalid(_): raise ValueError("nonfinite JSON")
    try:
        return json.loads(raw.decode("utf-8"),object_pairs_hook=unique,parse_constant=invalid,parse_float=Decimal if exact else float)
    except InvalidOperation as error:
        raise ValueError("invalid decimal JSON value") from error

def pinned_module(path,pin,name):
    # Only exact, separately reviewed companion source bytes execute.
    raw=bounded(path,128*1024)
    if sha(raw)!=pin: raise ValueError("companion module does not match pinned source")
    module=types.ModuleType(name)
    exec(compile(raw,name,"exec"),module.__dict__)
    return module

def same_json(a,b):
    if type(a) is not type(b):return False
    if isinstance(a,dict):return a.keys()==b.keys() and all(same_json(a[k],b[k]) for k in a)
    if isinstance(a,list):return len(a)==len(b) and all(same_json(x,y) for x,y in zip(a,b))
    return a==b

def review_result_binding(notebook,result,binding):
    if (not isinstance(binding,dict) or set(binding)!={"cell_id"}
            or not isinstance(binding["cell_id"],str) or not binding["cell_id"]):
        raise ValueError("explicit result cell ID required")
    name=binding["cell_id"]
    status="unavailable"
    if isinstance(notebook,dict) and isinstance(result,dict):
        matches=[c for c in notebook.get("cells",[]) if isinstance(c,dict) and c.get("cell_type")=="code" and c.get("id")==name]
        if len(matches)==1:
            outputs=matches[0].get("outputs")
            if isinstance(outputs,list) and len(outputs)==1 and isinstance(outputs[0],dict):
                output=outputs[0]
                text=output.get("text")
                if isinstance(text,list) and all(isinstance(x,str) for x in text):text="".join(text)
                if output.get("output_type")=="stream" and output.get("name")=="stdout" and isinstance(text,str):
                    try: observed=parse(text.encode("utf-8"),exact=True)
                    except (ValueError,UnicodeError,RecursionError):observed=None
                    if isinstance(observed,dict):status="match" if same_json(observed,result) else "different"
    return {"cell_id":name,"status":status,"matches":status=="match"}

def verify(contract_bytes,pin,root,cue,rank):
    if not isinstance(pin,str) or not re.fullmatch(r"[0-9a-f]{64}",pin) or sha(contract_bytes)!=pin:
        raise ValueError("approved contract SHA-256 mismatch")
    contract=parse(contract_bytes)
    base_keys={"manifest","notebook_plan","notebook_receipts","draw_plan"}
    if not isinstance(contract,dict) or set(contract) not in (base_keys,base_keys|{"result_binding"}):
        raise ValueError("explicit research contract required")
    approved=validate_manifest(contract["manifest"])
    actual=scan(Path(root),"candidate")
    evidence={row["path"]:row for row in actual["files"]}
    def read(name,limit,exact=False):
        if name not in evidence:return None
        raw=bounded(Path(root)/name,limit)
        if len(raw)!=evidence[name]["size"] or sha(raw)!=evidence[name]["sha256"]:
            raise ValueError("candidate changed after scan")
        return parse(raw,exact=exact)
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
    bound=None
    if "result_binding" in contract:
        bound=review_result_binding(nb,read("result.json",4*1024*1024,exact=True),contract["result_binding"])
        gates["result_matches_notebook"]=bound["matches"]
    # A second scan prevents ordinary file changes during semantic reads
    # from being confused with the initial quiet-folder observation.
    if not compare(actual,scan(Path(root),"candidate"))["matches"]:
        raise ValueError("candidate changed during review")
    report={"schema":"research-delivery-gate-v1" if bound is None else "research-delivery-gate-v2","accepted":all(gates.values()),"gates":gates,
            "notebook":nb_result,"draw_blocks":draw_result}
    if bound is not None:report["result_binding"]=bound
    return report

GATE_LABELS={
    "approved_roster":"Approved artifact roster",
    "received_roster":"Received artifact roster",
    "delivery_matches":"Exact delivery bytes",
    "notebook_evidence_matches":"Notebook output provenance",
    "draw_blocks_distinct":"Distinct resampling blocks",
    "result_matches_notebook":"Result JSON matches captured notebook output",
}
STATUS_LABELS={"match":"Match","missing":"Missing","input_changed":"Input changed",
               "output_changed":"Output changed","upstream_unverified":"Upstream unverified"}

def render_html(result):
    """Self-contained, printable view of the same bounded JSON verdict."""
    count=sum(result["gates"].values())
    esc=lambda value:escape(str(value),quote=True)
    def tag(ok):
        return '<span class="tag '+("pass" if ok else "fail")+'">'+("Match" if ok else "Review")+'</span>'
    gates="".join('<li><span>'+esc(GATE_LABELS[key])+'</span>'+tag(result["gates"][key])+'</li>' for key in GATE_LABELS if key in result["gates"])
    n=result["notebook"]
    notebook=('<p class="muted">Notebook evidence unavailable.</p>' if n is None else
        '<ul class="rows">'+''.join('<li><code>'+esc(row["id"])+'</code><span>'+esc(STATUS_LABELS.get(row["status"],"Unknown"))+'</span></li>' for row in n["cells"])+'</ul>')
    d=result["draw_blocks"]
    if d is None:
        draws='<p class="muted">Resampling evidence unavailable.</p>'
    else:
        draws='<p class="stat">'+esc(d["distinct_verified_block_count"])+' / '+esc(d["expected_worker_count"])+'<span>distinct verified worker blocks</span></p>'
        for title,items in (("Missing workers",d["missing_workers"]),("Mismatched workers",d["mismatched_workers"]),("Repeated full blocks",[" · ".join(group) for group in d["duplicate_full_blocks"]])):
            if items:draws+='<h3>'+title+'</h3><ul class="rows">'+''.join('<li><code>'+esc(item)+'</code></li>' for item in items)+'</ul>'
    bound=result.get("result_binding")
    if bound is not None:
        notebook+='<h3>Result binding</h3><p><code>'+esc(bound["cell_id"])+'</code> · '+esc(bound["status"])+'</p>'
    state="Accepted" if result["accepted"] else "Review required"
    palette="pass" if result["accepted"] else "fail"
    return """<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Research delivery receipt</title><style>
:root{color-scheme:light;--ink:#192a35;--muted:#566b78;--line:#dce5e8;--paper:#fff;--pass:#12634b;--fail:#9a4826}
*{box-sizing:border-box}body{margin:0;background:#edf2f4;color:var(--ink);font:16px/1.55 system-ui,-apple-system,Segoe UI,sans-serif}main{max-width:930px;margin:0 auto;padding:40px 22px 60px}
header{padding:30px 32px;background:#172e3c;color:white;border-radius:14px}header p{color:#c7dbe2;margin:4px 0}h1{font-size:clamp(24px,4vw,36px);line-height:1.2;letter-spacing:-.03em;margin:6px 0 18px}h2{font-size:19px;margin:0 0 12px}h3{font-size:14px;margin:14px 0 4px}.eyebrow{font-size:12px;letter-spacing:.13em;text-transform:uppercase}.tag{display:inline-block;border-radius:7px;font-weight:650;font-size:13px;padding:4px 10px;white-space:nowrap}.pass{color:var(--pass);background:#e3f4eb}.fail{color:var(--fail);background:#fff0e6}.card{border:1px solid var(--line);background:var(--paper);border-radius:12px;padding:22px;margin-top:16px;min-width:0}.grid{display:grid;grid-template-columns:1fr 1fr;gap:16px}.rows{list-style:none;padding:0;margin:0}.rows li{display:flex;gap:12px;align-items:center;justify-content:space-between;padding:11px 0;border-bottom:1px solid var(--line)}.rows li:last-child{border:0}.rows code{overflow-wrap:anywhere;font-size:13px}.muted,footer{color:var(--muted)}.stat{font-size:34px;letter-spacing:-.04em;line-height:1.3;margin:4px 0 12px}.stat span{display:block;font-size:13px;letter-spacing:0;color:var(--muted)}footer{font-size:13px;margin:20px 4px}@media(max-width:640px){main{padding:16px 12px 30px}.grid{grid-template-columns:1fr}header{padding:24px}.card{padding:16px}.rows li{align-items:flex-start}}@media print{body{background:white}main{padding:0}header{background:white;color:var(--ink);border:1px solid var(--line)}header p{color:var(--muted)}.card{break-inside:avoid}.grid{display:block}}
</style><main><header><p class="eyebrow">PackReceipt · CueTax · RankLineage</p><h1>Research delivery receipt</h1>"""+'<span class="tag '+palette+'">'+state+'</span><p>'+str(count)+' of '+str(len(result['gates']))+''' declared gates match</p></header>
<section class="card"><h2>Acceptance gates</h2><ul class="rows">'''+gates+'''</ul></section>
<div class="grid"><section class="card"><h2>Notebook evidence</h2>'''+notebook+'''</section>
<section class="card"><h2>Resampling evidence</h2>'''+draws+'''</section></div>
<footer>Declared evidence only. This report does not establish statistical independence, scientific correctness, authenticity or model quality. A failed gate requires review; it never authorizes a retry or overwrite.</footer></main></html>'''

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("contract",type=Path);p.add_argument("candidate",type=Path)
    p.add_argument("--require-contract-sha256",required=True)
    p.add_argument("--cue-source",type=Path,default=CUE_SOURCE)
    p.add_argument("--rank-source",type=Path,default=RANK_SOURCE)
    p.add_argument("--format",choices=("json","html"),default="json")
    a=p.parse_args()
    try:
        cue=pinned_module(a.cue_source,CUE_SHA,"pinned_notebook_receipt")
        rank=pinned_module(a.rank_source,RANK_SHA,"pinned_resample_receipt")
        result=verify(bounded(a.contract,32*1024*1024),a.require_contract_sha256,a.candidate,cue,rank)
    except (ValueError,TypeError,AttributeError,OSError,RecursionError,KeyError) as e:p.error(str(e))
    print(render_html(result) if a.format=="html" else json.dumps(result,ensure_ascii=False,indent=2))
    return 0 if result["accepted"] else 1
if __name__=="__main__":raise SystemExit(main())
