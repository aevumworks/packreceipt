"""No-install independent model-shard delivery trial, invented four-byte data."""
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1]

def fixture(name,value):
    header=json.dumps({name:{"dtype":"F32","shape":[1],"data_offsets":[0,4]}},sort_keys=True,separators=(",",":")).encode()
    header+=b" "*(-len(header)%8)
    return struct.pack("<Q",len(header))+header+struct.pack("<f",value)

def trial(prefix=None,cwd=None):
    prefix=prefix or [sys.executable,"-S","-B","-m","packreceipt"]
    cwd=cwd or ROOT
    with tempfile.TemporaryDirectory(prefix="model-roster-trial-") as td:
        root=Path(td);a=root/"a.safetensors";b=root/"b.safetensors";index=root/"model.safetensors.index.json"
        approved=json.dumps({"metadata":{"total_size":8},"weight_map":{"x":a.name,"y":b.name}},sort_keys=True).encode()
        index.write_bytes(approved);pin=hashlib.sha256(approved).hexdigest()
        x=fixture("x",1);y=fixture("y",2)
        cases=[]
        for name,av,bv,want,p in [("match",x,y,0,pin),("swap_equal_bytes",y,x,1,pin),("duplicate",x,x,1,pin),("truncated",x,y[:-1],2,pin),("wrong_pin",x,y,2,"0"*64)]:
            a.write_bytes(av);b.write_bytes(bv)
            proc=subprocess.run(prefix+["safetensors-index-review",str(index),"--shard",str(a),"--shard",str(b),"--require-index-sha256",p],cwd=cwd,capture_output=True,timeout=20)
            assert proc.returncode==want,(name,proc.returncode,proc.stderr)
            assert a.read_bytes()==av and b.read_bytes()==bv and index.read_bytes()==approved
            report=json.loads(proc.stdout) if want!=2 else None
            if name=="swap_equal_bytes":
                assert report["declared_payload_bytes"]==8 and report["wrong_owner_keys"]==["x","y"]
            if report:assert report["payload_bytes_read"]==0
            cases.append({"case":name,"exit":want,"receipt":report})
    return {"cases":cases,"verdict_count":len(cases),"trial_ok":True}
if __name__=="__main__":print(json.dumps(trial(),sort_keys=True,indent=2))
