"""Synthetic tokenizer save/reload identity, no downloaded model or weights."""
import itertools,json,subprocess,sys
from packreceipt.tokenizer_roundtrip import compare_ids
import tokenizers as t
from tokenizers.models import WordLevel
from tokenizers.pre_tokenizers import Whitespace
from tokenizers.normalizers import Lowercase,NFC,NFKC,NFD,StripAccents,Sequence
def compiled(tok):
    return tok.compile() if hasattr(tok,"compile") else tok
def observe(tok,probes):
    c=compiled(tok)
    return [list(c.encode(s,add_special_tokens=False).ids) for s in probes]
def replay():
    profiles=[
        ("lower",Lowercase,"ABC","abc"),
        ("nfkc",NFKC,"Ａ","A"),
        ("nfc",NFC,"é","e\u0301"),
        ("accent",lambda:Sequence([NFD(),StripAccents()]),"café","cafe"),
        ("distinct",Lowercase,"alpha","beta"),
    ]
    rows=[]
    for (name,normalizer,first,second),reverse,flags in itertools.product(profiles,(False,True),((True,True),(False,True),(False,False))):
        tok=t.Tokenizer(WordLevel({"[UNK]":0,"plain":1},unk_token="[UNK]"))
        tok.normalizer=normalizer();tok.pre_tokenizer=Whitespace()
        left,right=(second,first) if reverse else (first,second)
        tok.add_tokens([t.AddedToken(left,normalized=flags[0]),t.AddedToken(right,normalized=flags[1]),t.AddedToken("later",normalized=True)])
        probes=[first,second,"later","plain",first+" later",second+" later"]
        initial=observe(tok,probes)
        raw=tok.to_str()
        restored=t.Tokenizer.from_str(raw)
        after=observe(restored,probes)
        rows.append({"id":f"{name}-{int(reverse)}-{int(flags[0])}{int(flags[1])}","probes":probes,"before":initial,"after":after,
            "declared_count_before":len(json.loads(raw)["added_tokens"]),"declared_count_after":len(json.loads(restored.to_str())["added_tokens"]),
            "json_equal":json.loads(raw)==json.loads(restored.to_str())})
    return {"tokenizers":t.__version__,"cases":len(rows),"probes":sum(len(r["probes"]) for r in rows),
        "changed_probes":sum(len(compare_ids(r["before"],r["after"])["different_probes"]) for r in rows),
        "changed_later_only":sum(r["before"][2]!=r["after"][2] for r in rows),"changed_rosters":sum(r["declared_count_before"]!=r["declared_count_after"] for r in rows),"rows":rows}
def validate(report):
    if report["cases"]!=30 or report["probes"]!=180 or report["changed_later_only"] or report["changed_rosters"] or any(not r["json_equal"] for r in report["rows"]):
        raise ValueError("fixture or unchanged controls differ")
    for row in report["rows"]:
        if (row["id"].startswith("distinct-") or not row["id"].endswith("-11")) and row["before"]!=row["after"]:
            raise ValueError("noncollision control differs")
    if report["tokenizers"]=="1.0.1" and report["changed_probes"]:
        raise ValueError("new version differs in tested fixture")
if __name__=="__main__":
    if "--repeat" in sys.argv:
        values=[]
        for _ in range(12):
            r=json.loads(subprocess.check_output([sys.executable,"-B","-m","examples.tokenizer_roundtrip_replay"]))
            validate(r);values.append(r["changed_probes"])
        print(json.dumps({"tokenizers":t.__version__,"changed_probes_per_process":values},sort_keys=True))
    else:
        r=replay();validate(r);print(json.dumps(r,sort_keys=True,ensure_ascii=True,separators=(",",":")))
