"""Native tokenizer output capability, bounded invented WordLevel fixtures."""
import hashlib,json
import tokenizers as t
from tokenizers.models import WordLevel
from tokenizers.pre_tokenizers import WhitespaceSplit

PREFIXES=("","甲","🧪","🧪甲","e\u0301","é","👩\u200d🔬","العربية")

def build():
    tok=t.Tokenizer(WordLevel({"[UNK]":0,"E":1,"left":2,"right":3,
                              **{f"w{i}":10+i for i in range(12)}},unk_token="[UNK]"))
    tok.pre_tokenizer=WhitespaceSplit()
    return tok

def compile_(tok):return tok.compile() if hasattr(tok,"compile") else tok
def pair(c, a,b):
    return c.encode((a,b),add_special_tokens=False) if hasattr(t,"CompiledTokenizer") else c.encode(a,b,add_special_tokens=False)

def sha(s):return hashlib.sha256(s.encode()).hexdigest()

def replay():
    paired=[]
    c=compile_(build())
    for prefix in PREFIXES:
        stem=(prefix+" ") if prefix else ""
        inp=[stem+"E left",stem+"E right"]
        expected=[0,1,2,0,1,3] if prefix else [1,2,1,3]
        e=pair(c,*inp);ids=list(e.ids)
        assert ids==expected,(prefix,ids)
        gold_index=len(expected)//2+int(bool(prefix))
        expect_span=(len(stem),len(stem)+1)
        capabilities={name:hasattr(e,name) for name in ("offsets","sequence_ids","word_ids","overflowing")}
        status="unavailable"
        owner=None;span=None
        if capabilities["offsets"] and capabilities["sequence_ids"]:
            owner=e.sequence_ids[gold_index];span=tuple(e.offsets[gold_index])
            status="matched" if owner==1 and span==expect_span and inp[owner][span[0]:span[1]]=="E" else "different"
        paired.append({"prefix":prefix,"source_sha256":[sha(s) for s in inp],"ids":ids,"expected_span":list(expect_span),
                       "observed_span":list(span) if span is not None else None,"expected_owner":1,"observed_owner":owner,"capabilities":capabilities,"span_status":status})
    long=" ".join(f"w{i}" for i in range(12))
    tok=build();full=list(compile_(tok).encode(long,add_special_tokens=False).ids);assert full==list(range(10,22))
    expected=[full[start:start+4] for start in range(0,9,2)]
    if hasattr(tok,"enable_truncation"):
        tok.enable_truncation(max_length=4,stride=2)
        e=compile_(tok).encode(long, add_special_tokens=False)
        stride_supported=True
    else:
        try:
            trunc=t.Truncation(max_length=4,stride=2)
            stride_supported=True
        except TypeError:
            stride_supported=False
            trunc=t.Truncation(max_length=4)
        e=compile_(tok).encode(long,add_special_tokens=False,truncation=trunc)
    values=[list(e.ids)]
    overflow_supported=hasattr(e,"overflowing")
    if overflow_supported:values.extend(list(x.ids) for x in e.overflowing)
    actual=set(i for row in values for i in row)
    return {"tokenizers":t.__version__,"pairs":paired,"window":{
        "source_sha256":sha(long),"full_ids":full,"expected_windows":expected,"observed_windows":values,
        "stride_supported":stride_supported,"overflow_supported":overflow_supported,
        "window_status":"matched" if stride_supported and overflow_supported and values==expected else "unavailable" if not(stride_supported and overflow_supported) else "different",
        "covered_unique_positions":len(actual),"expected_positions":len(full),"leading_window_matches":values[0]==expected[0]}}
if __name__=="__main__":print(json.dumps(replay(),sort_keys=True,ensure_ascii=True))
