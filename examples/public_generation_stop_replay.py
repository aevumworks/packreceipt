"""Pinned public Qwen actual tokenizer/config loaders, invented token traces only."""
import argparse
import hashlib
import json
import os
from pathlib import Path
from examples.public_chat_token_replay import PINS
from examples.generation_stop_review import review,stop_index

GEN_PINS={
    "qwen25":"f7e7ce458658b2d40d9eb213b91b77a8bf698845ab89360976722d7ac46928a3",
    "qwen3":"9e9e031ae8bca36eefcdcdd0b35d83c61baa01e31d68d5f5a961c9ca1a4b95bf",
}


def replay(root):
    os.environ["HF_HUB_OFFLINE"]="1"
    os.environ["TRANSFORMERS_OFFLINE"]="1"
    from transformers import AutoTokenizer,AutoConfig,GenerationConfig
    rows=[]
    for key in GEN_PINS:
        folder=(root/key).resolve()
        for name,pin in dict(PINS[key],generation_config=GEN_PINS[key]).items():
            path=folder/("generation_config.json" if name=="generation_config" else name)
            if path.stat().st_size>20000000 or hashlib.sha256(path.read_bytes()).hexdigest()!=pin:
                raise ValueError("public artifact pin mismatch")
        t=AutoTokenizer.from_pretrained(str(folder),local_files_only=True,trust_remote_code=False)
        model=AutoConfig.from_pretrained(str(folder),local_files_only=True,trust_remote_code=False)
        approved=GenerationConfig.from_pretrained(str(folder),local_files_only=True)
        fallback=GenerationConfig.from_model_config(model)
        exact={"eos_token_id":approved.eos_token_id}
        scalar={"eos_token_id":fallback.eos_token_id}
        a=t.encode("A",add_special_tokens=False);b=t.encode("B",add_special_tokens=False)
        assert len(a)==1 and len(b)==1
        end=t.eos_token_id;other=t.convert_tokens_to_ids("<|endoftext|>")
        assert t.encode("<|endoftext|>",add_special_tokens=False)==[other]
        assert t.encode("<|im_end|>",add_special_tokens=False)==[end]
        traces={"primary":a+[end]+b,"secondary":a+[other]+b+[end],"no_eos":a+b,
                "secondary_final":a+[other],"primary_first":[end]+a+[other]}
        probes=[{"case":name,"approved_stop_index":stop_index(ids,exact),
                 "fallback_stop_index":stop_index(ids,scalar)} for name,ids in traces.items()]
        evidence=review(exact,scalar)
        assert evidence["missing_ids"]==[other] and not evidence["matched"]
        assert sum(p["approved_stop_index"]!=p["fallback_stop_index"] for p in probes)==2
        rows.append({"artifact":key,"generation_config_sha256":GEN_PINS[key],
                     "tokenizer_eos_id":end,"tokenizer_eos_token":t.eos_token,
                     "generation_eos_tokens":[t.convert_ids_to_tokens(i) for i in approved.eos_token_id],
                     "generation_pad_id":approved.pad_token_id,"review":evidence,"invented_traces":probes})
    return {"models":rows,"inference_executed":False}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("tokenizer_root",type=Path)
    print(json.dumps(replay(p.parse_args().tokenizer_root),indent=2))
