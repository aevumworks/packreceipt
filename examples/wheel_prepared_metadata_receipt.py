"""Compare selected prepared Requires-External declarations with a built wheel."""
import argparse
from collections import Counter
from email.parser import BytesParser
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile,BadZipFile

LIMIT=128*1024

def fields(raw):
    if len(raw)>LIMIT:raise ValueError("metadata budget")
    msg=BytesParser().parsebytes(raw)
    if msg.defects:raise ValueError("malformed metadata")
    for key in ("Name","Version","Metadata-Version"):
        if len(msg.get_all(key,[]))!=1:raise ValueError("missing or ambiguous identity")
    return tuple(msg[k] for k in ("Name","Version")),Counter(msg.get_all("Requires-External",[]))

def review(prepared,wheel):
    expected_id,expected=fields(prepared)
    with ZipFile(wheel) as archive:
        members=[x for x in archive.infolist() if x.filename.endswith(".dist-info/METADATA") and x.filename.count("/")==1]
        if len(members)!=1 or members[0].file_size>LIMIT:raise ValueError("unique bounded METADATA required")
        actual_id,actual=fields(archive.read(members[0]))
    return {"matched":expected_id==actual_id and expected==actual,"identity_matches":expected_id==actual_id,
            "missing":dict(sorted((expected-actual).items())),"unexpected":dict(sorted((actual-expected).items()))}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("prepared",type=Path);p.add_argument("wheel",type=Path);p.add_argument("--require-prepared-sha256",required=True)
    a=p.parse_args()
    try:
        with a.prepared.open("rb") as f:raw=f.read(LIMIT+1)
        if hashlib.sha256(raw).hexdigest()!=a.require_prepared_sha256:raise ValueError("approval pin")
        r=review(raw,a.wheel)
    except (OSError,ValueError,BadZipFile,RuntimeError,NotImplementedError):p.exit(2,"Prepared metadata evidence unavailable\n")
    print(json.dumps(r,sort_keys=True));return int(not r["matched"])
if __name__=="__main__":raise SystemExit(main())
