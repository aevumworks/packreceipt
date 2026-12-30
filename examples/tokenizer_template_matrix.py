import json
from itertools import product
from collections import Counter
import tokenizers as t
from tokenizers.models import WordLevel
from tokenizers.pre_tokenizers import WhitespaceSplit
from tokenizers.processors import TemplateProcessing

def build():
    tok=t.Tokenizer(WordLevel({"[UNK]":0,"[CLS]":1,"[SEP]":2,**{f"w{i}":10+i for i in range(12)}},unk_token="[UNK]"))
    tok.pre_tokenizer=WhitespaceSplit();tok.post_processor=TemplateProcessing(single="[CLS] $A [SEP]",special_tokens=[("[CLS]",1),("[SEP]",2)])
    return tok

def expected(n,budget,stride,direction):
    seq=list(range(10,10+n));order=seq if direction=="right" else seq[::-1]
    result=[]
    for i in range(0,n,budget-stride):
        v=order[i:i+budget];v=v if direction=="right" else v[::-1]
        result.append({"ids":[1,*v,2],"mask":[1,*([0]*len(v)),1]})
        if i+budget>=n:break
    return result

def run():
    rows=[]
    for n,total,stride,direction in product((7,11,12),(6,7,8),(0,1,2),("left","right")):
        source=" ".join(f"w{i}" for i in range(n))
        wanted=expected(n,total-2,stride,direction)
        for route in ("configured","naive_encoded","content_then_template"):
            x=build()
            if route=="configured":
                x.enable_truncation(max_length=total,stride=stride,direction=direction)
                e=x.encode(source)
            elif route=="naive_encoded":
                e=x.encode(source);e.truncate(total,stride=stride,direction=direction)
            else:
                e=x.encode(source,add_special_tokens=False);e.truncate(total-2,stride=stride,direction=direction)
                e=x.post_process(e,add_special_tokens=True)
            got=[{"ids":list(z.ids),"mask":list(z.special_tokens_mask)} for z in (e,*e.overflowing)]
            active={i for w in got for i,m in zip(w["ids"],w["mask"]) if m==0}
            rows.append({"n":n,"total":total,"stride":stride,"direction":direction,"route":route,"matches":got==wanted,
                         "leading_matches":got[0]==wanted[0],"full_coverage":len(active)==n,
                         "windows":len(got),"expected_windows":len(wanted)})
    summary={}
    for route,direction in product(("configured","naive_encoded","content_then_template"),("left","right")):
        block=[r for r in rows if r["route"]==route and r["direction"]==direction]
        summary[f"{route}/{direction}"]={"cases":len(block),"matches":sum(r["matches"] for r in block),
            "leading":sum(r["leading_matches"] for r in block),"full_coverage":sum(r["full_coverage"] for r in block)}
    return {"tokenizers":t.__version__,"summary":summary,"rows":rows}
if __name__=="__main__":print(json.dumps(run(),sort_keys=True))
