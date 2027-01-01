"""Combine actual uv environment evidence with native Safetensors fixtures."""
from pathlib import Path
import tempfile
import subprocess
import sys
import json
import hashlib
import safetensors
import numpy as np
from safetensors.numpy import save_file
from examples.uv_runtime_ownership_replay import run

ROOT=Path(__file__).resolve().parents[1]
def sha(raw):return hashlib.sha256(raw).hexdigest()
def dump(value):return json.dumps(value,sort_keys=True,separators=(",",":")).encode()

def trial():
    cases=[]
    with tempfile.TemporaryDirectory(prefix="native-model-input-") as td:
        root=Path(td);a=root/"a.safetensors";b=root/"b.safetensors"
        index=dump({"metadata":{"total_size":32},"weight_map":{"x":a.name,"y":b.name}})
        idx=root/"index.json";idx.write_bytes(index)
        plan=root/"plan.json";contract=root/"contract.json";metadata=root/"metadata.json"
        def capture(label,c,raw):
            plan_bytes=dump({"schema":"model-input-review-v1","index_sha256":sha(index),"runtime_contract_sha256":sha(c),"shards":[a.name,b.name]})
            plan.write_bytes(plan_bytes);contract.write_bytes(c);metadata.write_bytes(raw)
            for swapped in (False,True):
                save_file({"y" if swapped else "x":np.arange(4,dtype=np.float32)},a)
                save_file({"x" if swapped else "y":np.arange(4,dtype=np.float32)},b)
                before=[sha(p.read_bytes()) for p in (a,b,idx,plan,contract,metadata)]
                p=subprocess.run([sys.executable,"-S","-B","-m","packreceipt","model-input-review",str(plan),"--require-plan-sha256",sha(plan_bytes),"--index",str(idx),"--shard",str(a),"--shard",str(b),"--runtime-contract",str(contract),"--metadata",str(metadata)],cwd=ROOT,capture_output=True,timeout=15)
                good_runtime=label in ("both","exact")
                expected=0 if good_runtime and not swapped else 1
                r=json.loads(p.stdout);assert p.returncode==expected
                assert r["weights"]["status"]==("mismatch" if swapped else "match")
                assert r["runtime"]["status"]==("match" if good_runtime else "mismatch")
                assert before==[sha(f.read_bytes()) for f in (a,b,idx,plan,contract,metadata)]
                cases.append({"runtime_state":label,"shards":"swapped" if swapped else "correct","exit":expected,
                              "weight_status":r["weights"]["status"],"runtime_status":r["runtime"]["status"],"payload_bytes_read":r["weights"]["receipt"]["payload_bytes_read"]})
        uv=run(capture=capture)
    assert len(cases)==8
    return {"uv":uv["uv"],"safetensors":safetensors.__version__,"numpy":np.__version__,"cases":cases}

if __name__=="__main__":print(json.dumps(trial(),sort_keys=True,indent=2))
