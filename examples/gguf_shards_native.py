"""Synthetic, local native GGUFWriter replay. No model weights."""
import hashlib
import json
from pathlib import Path
import shutil
import tempfile

import gguf
import numpy as np

from packreceipt.gguf_shard_review import review

def build(p, marker):
    p.mkdir()
    w=gguf.GGUFWriter(p/"demo.gguf","llama",split_max_tensors=1)
    w.add_tensor("first_",np.array([marker,2,3,4],dtype=np.float32))
    w.add_tensor("second",np.array([5,6,7,8],dtype=np.float32))
    w.write_header_to_file()
    w.write_kv_data_to_file()
    w.write_tensors_to_file()
    w.close()
    return sorted(p.glob("*.gguf"))

def main():
    with tempfile.TemporaryDirectory() as d:
        root=Path(d)
        orig=build(root/"orig",1)
        change=build(root/"change",9)
        pins={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in orig}
        newpins={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in change}
        assert pins[orig[0].name]!=newpins[orig[0].name]
        assert pins[orig[1].name]==newpins[orig[1].name]
        result={}
        def check(label,first,approved,s,i):
            r=review(first,approved)
            assert (r["structure_ok"],r["identity_ok"])==(s,i),(label,r)
            result[label]=[s,i]
        check("approved",orig[0],pins,True,True)
        check("changed_payload",change[0],pins,True,False)
        assert review(orig[0])["shards"][0]["header_sha256"]==review(change[0])["shards"][0]["header_sha256"]
        shutil.copyfile(orig[1],change[1])
        check("approved_reused_second",change[0],newpins,True,True)
        change[1].unlink()
        check("missing",change[0],pins,False,False)
        shutil.copyfile(change[0],change[1])
        check("repeated_index",change[0],pins,False,False)
        blob=orig[1].read_bytes()
        assert blob.count(b"second")==1
        change[1].write_bytes(blob.replace(b"second",b"first_"))
        check("duplicate_tensor",change[0],pins,False,False)
        print(json.dumps(result,sort_keys=True))
if __name__=="__main__":
    main()
