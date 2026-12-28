"""Actual public Qwen tokenizer only; no model weights or inference."""
import hashlib
import json
import os
from pathlib import Path
import sys
from examples.public_padded_token_replay import PINS
from examples.overflow_window_receipt import observe,compare

def replay(path):
    os.environ["HF_HUB_OFFLINE"]="1";os.environ["TRANSFORMERS_OFFLINE"]="1"
    import transformers
    from transformers import AutoTokenizer
    if transformers.__version__!="4.57.1":raise ValueError("wrong tokenizer version")
    path=Path(path)
    for name,pin in PINS.items():
        raw=(path/name).read_bytes()
        if len(raw)>20_000_000 or hashlib.sha256(raw).hexdigest()!=pin:raise ValueError("tokenizer pin")
    t=AutoTokenizer.from_pretrained(path,local_files_only=True,trust_remote_code=False)
    docs={"document-a":"alpha beta gamma delta "*8,"document-b":"alpha beta gamma delta "*8,
          "document-c":"separate final report "*5}
    keys=list(docs)
    def capture(texts,owners,stride):
        b=t(texts,add_special_tokens=False,truncation=True,max_length=12,stride=stride,
            return_overflowing_tokens=True,return_offsets_mapping=True)
        counts={};rows=[]
        for owner,ids,offsets in zip(b["overflow_to_sample_mapping"],b["input_ids"],b["offset_mapping"]):
            sid=owners[owner];window=counts.get(sid,0);counts[sid]=window+1
            rows.append({"source_id":sid,"window":window,"input_ids":ids,"offset_mapping":[list(p) for p in offsets]})
        return rows
    approved=sum((capture([v],[k],4) for k,v in docs.items()),[])
    batched=capture(list(docs.values()),keys,4)
    swapped=[{**r,"source_id":{"document-a":"document-b","document-b":"document-a"}.get(r["source_id"],r["source_id"])} for r in batched]
    no_stride=capture(list(docs.values()),keys,0)
    repeated=[dict(r) for r in batched]
    repeated[0]["offset_mapping"]=[[a+1,b+1] for a,b in repeated[0]["offset_mapping"]]
    x=observe(approved)
    cases={name:compare(x,observe(rows)) for name,rows in (("batched",batched),("swapped_source_ids",swapped),("no_stride",no_stride),("changed_offsets",repeated))}
    if [v["matched"] for v in cases.values()]!=[True,False,False,False] or not cases["swapped_source_ids"]["same_ordered_token_payloads"] or not cases["swapped_source_ids"]["same_ordered_offsets"]:
        raise ValueError("unexpected native window replay")
    return {"transformers":transformers.__version__,"source_count":len(keys),
            "windows_by_source":[sum(r["source_id"]==k for r in approved) for k in keys],
            "cases":cases}

if __name__=="__main__":print(json.dumps(replay(sys.argv[1]),sort_keys=True,indent=2))
