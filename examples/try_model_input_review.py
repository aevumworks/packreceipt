"""No-install two-axis model input preflight with invented local inputs."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from examples.try_safetensors_index import fixture

ROOT=Path(__file__).resolve().parents[1]
def dump(x):return json.dumps(x,sort_keys=True,separators=(",",":")).encode()
def digest(x):return hashlib.sha256(x).hexdigest()
def trial(prefix=None,cwd=None):
    prefix=prefix or [sys.executable,"-S","-B","-m","packreceipt"];cwd=cwd or ROOT
    with tempfile.TemporaryDirectory(prefix="model-input-trial-") as td:
        base=Path(td);a=base/"a.safetensors";b=base/"b.safetensors"
        x=fixture("tensor.x",1);y=fixture("tensor.y",2)
        approved_index=dump({"metadata":{"total_size":8},"weight_map":{"tensor.x":a.name,"tensor.y":b.name}})
        approved_runtime=dump({"schema":"uv-runtime-roster-v1","modules":{"fixture_module":[{"name":"fixture-pkg","version":"1"}]}})
        environment={"schema":{"version":"preview"},"environment":{"packages":{"managed":{"name":"fixture-pkg","version":"1"}}},"resolution":{"managed":{"name":"fixture-pkg","version":"1"}},"modules":{"fixture_module":{"owners":[{"package_id":"managed"}]}}}
        stale=json.loads(dump(environment));stale["environment"]["packages"]["unmanaged"]={"name":"leftover","version":"1"}
        plan=dump({"schema":"model-input-review-v1","index_sha256":digest(approved_index),"runtime_contract_sha256":digest(approved_runtime),"shards":[a.name,b.name]})
        p=base/"approved-plan.json";idx=base/"index.json";contract=base/"runtime.json";meta=base/"metadata.json";p.write_bytes(plan);contract.write_bytes(approved_runtime)
        cases=[]
        for weight,want_weight in (("correct","match"),("swapped","mismatch"),("invalid_pin","unavailable")):
            for runtime,want_runtime in (("correct","match"),("retained","mismatch"),("invalid_metadata","unavailable")):
                a.write_bytes(y if weight=="swapped" else x);b.write_bytes(x if weight=="swapped" else y)
                index=approved_index if weight!="invalid_pin" else approved_index+b"\n"
                metadata=dump(environment if runtime=="correct" else stale) if runtime!="invalid_metadata" else b"{}"
                idx.write_bytes(index);meta.write_bytes(metadata)
                cmd=prefix+["model-input-review",str(p),"--require-plan-sha256",digest(plan),"--index",str(idx),"--shard",str(a),"--shard",str(b),"--runtime-contract",str(contract),"--metadata",str(meta)]
                r=subprocess.run(cmd,cwd=cwd,capture_output=True,timeout=15);report=json.loads(r.stdout)
                expected=2 if "unavailable" in (want_weight,want_runtime) else 1 if "mismatch" in (want_weight,want_runtime) else 0
                assert r.returncode==expected and report["weights"]["status"]==want_weight and report["runtime"]["status"]==want_runtime
                assert p.read_bytes()==plan and contract.read_bytes()==approved_runtime and idx.read_bytes()==index and meta.read_bytes()==metadata
                cases.append({"weights":weight,"runtime":runtime,"exit":r.returncode,"report":report})
        bad=cmd.copy();bad[bad.index("--require-plan-sha256")+1]="0"*64
        r=subprocess.run(bad,cwd=cwd,capture_output=True,timeout=15);assert r.returncode==2
        return {"cases":cases,"wrong_approval_exit":2,"trial_ok":True}
if __name__=="__main__":print(json.dumps(trial(),sort_keys=True,indent=2))
