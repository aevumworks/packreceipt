"""Required fixed prefix/suffix window and mask receipt for a synthetic tokenizer."""
import hashlib,json,sys
from pathlib import Path
from packreceipt.tokenizer_capability import source_digest
SOURCE=" ".join(f"w{i}" for i in range(12))
FULL=list(range(3,15))
FIXTURE=Path(__file__).with_name("tokenizer-template-fixture.json")
FIXTURE_PIN="b9c79c45da47bc8bb3d44194d6f0434e65a8d661b1180b808164b2c4402fc1fe"

def write(obj):return (json.dumps(obj,ensure_ascii=True,sort_keys=True,separators=(",",":"))+"\n").encode("ascii")
def plan():
    return {"schema":"token-capability-plan-v2","pairs":[],"windows":[{"id":f"template-{d}","source":SOURCE,
            "full_ids":FULL,"max_length":6,"stride":2,"direction":d,"prefix_ids":[1],"suffix_ids":[2]} for d in ("left","right")]}
def capture(mode):
    import tokenizers as t
    x=FIXTURE.read_bytes()
    if hashlib.sha256(x).hexdigest()!=FIXTURE_PIN:raise ValueError("synthetic fixture differs")
    approved=plan();p=hashlib.sha256(write(approved)).hexdigest()
    result=[]
    for window in approved["windows"]:
        direction=window["direction"]
        tok=t.Tokenizer.from_str(x.decode())
        c=tok.compile() if hasattr(tok,"compile") else tok
        full=list(c.encode(SOURCE,add_special_tokens=False).ids)
        if not hasattr(tok,"enable_truncation"):
            if mode!="configured":raise ValueError("requested native manual route unavailable")
            e=c.encode(SOURCE,truncation=t.Truncation(max_length=6,direction=direction))
        elif mode=="configured":
            tok.enable_truncation(max_length=6,stride=2,direction=direction);e=tok.encode(SOURCE)
        elif mode=="manual":
            e=tok.encode(SOURCE,add_special_tokens=False);e.truncate(4,stride=2,direction=direction);e=tok.post_process(e,add_special_tokens=True)
        elif mode=="naive":
            e=tok.encode(SOURCE);e.truncate(6,stride=2,direction=direction)
        else:raise ValueError("unknown mode")
        def row(enc):
            return {"ids":list(enc.ids),"special_mask":list(enc.special_tokens_mask) if hasattr(enc,"special_tokens_mask") else None}
        leading=row(e)
        result.append({"id":window["id"],"source_sha256":source_digest(SOURCE),"full_ids":full,"leading":leading,
                       "windows":[leading,*[row(z) for z in e.overflowing]] if hasattr(e,"overflowing") else None})
    return {"schema":"token-capability-capture-v2","plan_sha256":p,"pairs":[],"windows":result}
if __name__=="__main__":
    import sys
    sys.stdout.buffer.write(write(plan() if sys.argv[1]=="--plan" else capture(sys.argv[1])))
