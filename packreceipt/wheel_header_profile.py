"""Check an admitted wheel against an explicit no-trailing-header-space profile."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import re
from zipfile import ZipFile,BadZipFile
from .wheel_record import review as record_review,MAX_BYTES

LIMIT=128*1024
KEY=re.compile(rb"[A-Za-z0-9-]{1,64}\Z")

def header_profile(raw):
    if type(raw) is not bytes or not 1<=len(raw)<=LIMIT:
        raise ValueError("bounded METADATA required")
    issues=[];count=0
    for ordinal,line in enumerate(raw.split(b"\n"),1):
        if line.endswith(b"\r"):line=line[:-1]
        if not line:break
        if b"\r" in line or b"\x00" in line:raise ValueError("unsupported header controls")
        key,sep,value=line.partition(b":")
        if not sep or not KEY.fullmatch(key):
            raise ValueError("single-line field profile required")
        value.decode("utf8")
        count+=1
        if count>2048:raise ValueError("header count budget")
        if value.endswith((b" ",b"\t")):
            issues.append({"line":ordinal,"field":key.decode("ascii").lower(),
                           "trailing_bytes":len(value)-len(value.rstrip(b" \t"))})
    if not count:raise ValueError("empty metadata header")
    return {"profile_match":not issues,"headers":count,"trailing_horizontal_space":issues}

def native_status(raw):
    import packaging
    from packaging.metadata import Metadata,ExceptionGroup
    try:Metadata.from_email(raw)
    except (ValueError,ExceptionGroup):return {"packaging":packaging.__version__,"accepted":False}
    return {"packaging":packaging.__version__,"accepted":True}

def inspect(path,*,native=False):
    with Path(path).open("rb") as f:raw=f.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES:raise ValueError("wheel budget")
    with ZipFile(io.BytesIO(raw)) as z:
        record=record_review(z)
        if not record["matched"]:return {"profile_match":False,"record_matches":False}
        names=z.namelist()
        rec,=[n for n in names if n.endswith(".dist-info/RECORD")]
        member=rec.rsplit("/",1)[0]+"/METADATA"
        if [n for n in names if n.endswith(".dist-info/METADATA")]!=[member] or z.getinfo(member).file_size>LIMIT:
            raise ValueError("unique bounded METADATA required")
        data=z.read(member)
    result=header_profile(data)
    result.update(record_matches=True,metadata_sha256=hashlib.sha256(data).hexdigest())
    if native:result["native_parser"]=native_status(data)
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("wheel");p.add_argument("--native",action="store_true");a=p.parse_args()
    try:r=inspect(a.wheel,native=a.native)
    except (ValueError,OSError,ImportError,BadZipFile,KeyError):p.exit(2,"wheel metadata evidence unavailable\n")
    print(json.dumps(r,sort_keys=True));return int(not r["profile_match"] or (a.native and not r.get("native_parser",{}).get("accepted",False)))
if __name__=="__main__":raise SystemExit(main())
