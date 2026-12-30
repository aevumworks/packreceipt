"""Native window coverage policy; static words uniquely identify ordinal positions."""
from collections import Counter
from itertools import product
import json
import tokenizers as t
from examples.tokenizer_capability_replay import build,compile_

def expected(full,budget,overlap,direction):
    x=full if direction=="right" else full[::-1]
    rows=[]
    for i in range(0,len(x),budget-overlap):
        v=x[i:i+budget];rows.append(v if direction=="right" else v[::-1])
        if i+budget>=len(x):break
    return rows

def replay():
    rows=[]
    for n,budget,stride,direction in product((7,11,12),(4,5,6),(0,1,2),("right","left")):
        text=" ".join(f"w{i}" for i in range(n));full=list(range(10,10+n));gold=expected(full,budget,stride,direction)
        for route in ("configured","manual"):
            tok=build()
            if hasattr(tok,"enable_truncation"):
                if route=="configured":tok.enable_truncation(max_length=budget,stride=stride,direction=direction)
                enc=compile_(tok).encode(text,add_special_tokens=False)
                if route=="manual":enc.truncate(budget,stride=stride,direction=direction)
                windows=[list(enc.ids),*[list(e.ids) for e in enc.overflowing]]
                state="matched" if windows==gold else "different"
            elif route=="configured":
                # New API supports truncation but not stride or overflow.
                try:
                    enc=compile_(tok).encode(text,add_special_tokens=False,truncation=t.Truncation(max_length=budget,direction=direction))
                    windows=[list(enc.ids)]
                except (TypeError,ValueError) as error: windows=[]
                state="unavailable"
            else:
                windows=[];state="unavailable"
            coverage=len(set(i for w in windows for i in w))
            rows.append({"n":n,"budget":budget,"stride":stride,"direction":direction,"route":route,
                         "expected":gold,"observed":windows,"state":state,"covered":coverage,"full_count":n,
                         "leading_matches":bool(windows) and windows[0]==gold[0]})
    summary={}
    for dir,route in product(("right","left"),("configured","manual")):
        block=[r for r in rows if (r["direction"],r["route"])==(dir,route)]
        summary[f"{dir}/{route}"]={"states":dict(Counter(r["state"] for r in block)),"leading_matches":sum(r["leading_matches"] for r in block),"full_coverage":sum(r["full_count"]==r["covered"] for r in block)}
    return {"tokenizers":t.__version__,"summary":summary,"rows":rows}
if __name__=="__main__":print(json.dumps(replay(),sort_keys=True))
