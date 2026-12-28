"""Actual pinned Qwen tokenizer, selected padded rows, no weights or inference."""
import hashlib,json,os,sys
from pathlib import Path
from packreceipt.padded_token_review import observe,review
from examples.public_prompt_contract_replay import fixtures
PINS={"tokenizer.json":"aeb13307a71acd8fe81861d94ad54ab689df773318809eed3cbe794b4492dae4",
"tokenizer_config.json":"d5d09f07b48c3086c508b30d1c9114bd1189145b74e982a265350c923acd8101",
"config.json":"660db3b73d788119c04535e48cf9be5f55bc3100841a718637ae695b442f27dd"}
def replay(path):
    os.environ["HF_HUB_OFFLINE"]="1"
    os.environ["TRANSFORMERS_OFFLINE"]="1"
    import transformers
    from transformers import AutoTokenizer
    if transformers.__version__!="4.57.1":raise ValueError("wrong tokenizer library")
    path=Path(path)
    for n,pin in PINS.items():
        f=path/n
        if f.stat().st_size>20_000_000 or hashlib.sha256(f.read_bytes()).hexdigest()!=pin:raise ValueError("artifact pin mismatch")
    t=AutoTokenizer.from_pretrained(path,local_files_only=True,trust_remote_code=False)
    options=dict(tokenize=False,add_generation_prompt=True,enable_thinking=False)
    texts=[t.apply_chat_template(m,**options) for m in fixtures()]
    standalone=[t.encode(text,add_special_tokens=False) for text in texts]
    def capture(side):
        t.padding_side=side
        batch=t(texts,padding=True,add_special_tokens=False,return_attention_mask=True)
        rows=[{"id":str(i+1),"input_ids":ids,"attention_mask":mask} for i,(ids,mask) in enumerate(zip(batch["input_ids"],batch["attention_mask"]))]
        if [[x for x,m in zip(row["input_ids"],row["attention_mask"]) if m] for row in rows]!=standalone:raise ValueError("unexpected active token change")
        return rows
    left,right=capture("left"),capture("right")
    approved=observe(left)
    changed_mask=[dict(r,attention_mask=rr["attention_mask"]) for r,rr in zip(left,right)]
    reorder=[left[1],left[0],left[2]]
    cases={}
    for name,rows in [("same",left),("right_padding",right),("wrong_mask",changed_mask),("row_reorder",reorder)]:
        o=observe(rows);cases[name]={"review":review(approved,o),"rows":o["rows"]}
    if [v["review"]["matched"] for v in cases.values()]!=[True,False,False,False]:raise ValueError("unexpected receipt")
    if all(r["terminal_active"] for r in cases["right_padding"]["rows"]):raise ValueError("expected padded terminal control")
    if not all(a["active_token_sha256"]==b["active_token_sha256"] for a,b in zip(approved["rows"],cases["right_padding"]["rows"])):raise ValueError("active sequence differs")
    return {"revision":"c1899de289a04d12100db370d81485cdf75e47ca","pins":PINS,"transformers":transformers.__version__,
            "pad_token_id":t.pad_token_id,"standalone_lengths":[len(x) for x in standalone],"cases":cases}
if __name__=="__main__":print(json.dumps(replay(sys.argv[1]),sort_keys=True,indent=2))
