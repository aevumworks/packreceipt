"""Native packaging admission of ordinary synthetic wheel metadata headers."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import hashlib
import sys
from collections import Counter
from examples.wheel_tag_replay import write_variant
from packreceipt.wheel_header_profile import inspect

FIELDS={"Metadata-Version":"2.5","Name":"demo","Version":"1.0","Summary":"Fictional sample",
        "Requires-Python":">=3.10","Requires-Dist":"example>=1","Provides-Extra":"test",
        "Dynamic":"Classifier","Project-URL":"Docs, https://example.invalid/",
        "Classifier":"Topic :: Utilities","License-Expression":"MIT","Description-Content-Type":"text/plain"}
def wheel(path,meta):
    prefix="demo-1.0.dist-info/"
    parts={"demo/__init__.py":b"# fictional\n",prefix+"METADATA":meta,
           prefix+"WHEEL":b"Wheel-Version: 1.0\nRoot-Is-Purelib: true\nTag: py3-none-any\n",prefix+"RECORD":b""}
    write_variant(path,parts,prefix+"RECORD")

def run():
    rows=[]
    with TemporaryDirectory() as d:
        path=Path(d)/"demo-1.0-py3-none-any.whl"
        for key,value in FIELDS.items():
            for suffix in (""," ","\t"):
                for newline in ("\n","\r\n"):
                    data={"Metadata-Version":"2.5","Name":"demo","Version":"1.0"}
                    data[key]=value+suffix
                    raw=(newline.join(k+": "+v for k,v in data.items())+newline*2+"body whitespace  "+newline).encode()
                    wheel(path,raw);before=path.read_bytes();r=inspect(path,native=True)
                    assert path.read_bytes()==before and r["record_matches"]
                    assert r["profile_match"]==(suffix=="")
                    if not suffix:assert r["native_parser"]["accepted"],(key,r)
                    rows.append({"field":key,"suffix":repr(suffix),"newline":repr(newline),**r})
    return {"rows":rows}
def summarize(report):
    rows=report["rows"]
    return {"packaging":rows[0]["native_parser"]["packaging"],"cases":len(rows),
            "profile_rejected":sum(not r["profile_match"] for r in rows),
            "native_rejected":sum(not r["native_parser"]["accepted"] for r in rows),
            "native_rejected_by_field":dict(Counter(r["field"] for r in rows if not r["native_parser"]["accepted"])),
            "rows_sha256":hashlib.sha256(json.dumps(rows,sort_keys=True,separators=(",",":")).encode()).hexdigest()}
if __name__=="__main__":
    report=run();print(json.dumps(summarize(report) if "--summary" in sys.argv else report,sort_keys=True,indent=2))
