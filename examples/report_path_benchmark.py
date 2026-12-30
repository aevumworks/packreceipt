"""Compare exact full/compact HTML output using invented file receipts."""
import hashlib
import json
from time import perf_counter
import unicodedata
from unittest.mock import patch
from packreceipt import core,report

def literal_reference(value):
    escapes={"\r":r"\r","\n":r"\n","\t":r"\t"}
    bidi={0x061c,0x200e,0x200f,*range(0x202a,0x202f),*range(0x2066,0x206a)}
    return "".join(escapes[ch] if ch in escapes else f"\\u{ord(ch):04x}"
        if unicodedata.category(ch) in {"Cc","Zl","Zp"} or ord(ch) in bidi else ch for ch in value)

def manifest(n,change):
    digest=hashlib.sha256(b"abc").hexdigest()
    files=[{"path":f"folder/{i//1000:03d}/中文 report {i:06d}.txt","size":3,"sha256":digest} for i in range(n)]
    if change:files[-1]=dict(files[-1],size=4,sha256=hashlib.sha256(b"abcd").hexdigest())
    return {"label":"fixture","files":files}

def replay():
    rows=[]
    for n,compact in ((100000,True),(30000,False)):
        data=core.compare(manifest(n,False),manifest(n,True))
        results=[];times={}
        for name,fn in (("scalar_reference",literal_reference),("printable_fast_path",report.path_text)):
            with patch.object(report,"path_text",fn):
                start=perf_counter();html=report.render(data,changes_only=compact);times[name]=perf_counter()-start
            results.append(html)
        assert results[0]==results[1]
        rows.append({"files":n,"compact":compact,"html_bytes":len(results[1].encode()),
            "sha256":hashlib.sha256(results[1].encode()).hexdigest(),"identical_html":True,"seconds":times})
    return rows
if __name__=="__main__":print(json.dumps(replay(),indent=2))
