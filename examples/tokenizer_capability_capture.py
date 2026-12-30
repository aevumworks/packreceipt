"""Build the independent synthetic plan, then capture actual tokenizer outputs."""
import argparse,hashlib,json
from pathlib import Path
from examples.tokenizer_capability_replay import PREFIXES,replay
from packreceipt.tokenizer_capability import source_digest

def write(data):return (json.dumps(data,ensure_ascii=True,sort_keys=True,separators=(",",":"))+"\n").encode("ascii")
def plan():
    pairs=[]
    for i,prefix in enumerate(PREFIXES):
        stem=prefix+" " if prefix else ""
        texts=[stem+"E left",stem+"E right"]
        ids=[0,1,2,0,1,3] if prefix else [1,2,1,3]
        index=len(ids)//2+int(bool(prefix))
        pairs.append({"id":f"pair-{i:02}","inputs":texts,"ids":ids,
                     "span":{"token_index":index,"source_index":1,"start":len(stem),"end":len(stem)+1}})
    return {"schema":"token-capability-plan-v1","pairs":pairs,
            "windows":[{"id":"configured-right","source":" ".join(f"w{i}" for i in range(12)),
                        "full_ids":list(range(10,22)),"max_length":4,"stride":2,"direction":"right"}]}
def capture():
    approved=plan();pin=hashlib.sha256(write(approved)).hexdigest();result=replay()
    pairs=[]
    for p,actual in zip(approved["pairs"],result["pairs"]):
        assert actual["source_sha256"]==[source_digest(t) for t in p["inputs"]]
        span=None
        if actual["observed_span"] is not None and actual["observed_owner"] is not None:
            span={"token_index":p["span"]["token_index"],"source_index":actual["observed_owner"],
                  "start":actual["observed_span"][0],"end":actual["observed_span"][1]}
        pairs.append({"id":p["id"],"source_sha256":actual["source_sha256"],"ids":actual["ids"],"span":span})
    w=result["window"];available=w["stride_supported"] and w["overflow_supported"]
    return {"schema":"token-capability-capture-v1","plan_sha256":pin,"pairs":pairs,
            "windows":[{"id":"configured-right","source_sha256":w["source_sha256"],"full_ids":w["full_ids"],
                        "leading_ids":w["observed_windows"][0],"windows":w["observed_windows"] if available else None}]}
if __name__=="__main__":
    import sys
    sys.stdout.buffer.write(write(plan() if "--plan" in sys.argv else capture()))
