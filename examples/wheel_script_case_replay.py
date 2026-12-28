"""Review independently downloaded, pinned public TSVZ wheels without installation."""
import argparse
import hashlib
import json
from pathlib import Path
from packreceipt.wheel_review import inspect

WHEELS={
    "tsvz-5.27-py3-none-any.whl":("f2f1173e02b997806dad6da234e1ffea21b92d1ff85b8bef7ebdd45d06496532",False),
    "tsvz-5.33-py3-none-any.whl":("2c6fc00186a6aa34ff82bd9113e575641bdf534cc84212a9a9ffcd9dee822b5e",False),
    "tsvz-5.33-py3-none-macosx_10_9_universal2.whl":("395b9e3923bd88fd7d8513d997a486a7329f6eddec390bb0e6368ffe50e10b2e",True),
}


def run(root):
    out=[]
    for name,(pin,expected) in WHEELS.items():
        p=root/name;before=hashlib.sha256(p.read_bytes()).hexdigest()
        if before!=pin:raise ValueError("public wheel pin mismatch")
        ordinary=inspect(p);r=inspect(p,require_posix_script_case_unique=True)
        s=r["checks"]["posix_script_case_unique"]
        assert ordinary["matched"] and s["matched"]==expected
        assert hashlib.sha256(p.read_bytes()).hexdigest()==pin
        out.append({"filename":name,"sha256":pin,"ordinary_record_and_tags_pass":True,"script_check":s})
    return {"cases":out,"installed_or_executed_wheels":0}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("wheel_directory",type=Path)
    print(json.dumps(run(p.parse_args().wheel_directory),sort_keys=True,indent=2))
