"""Native Safetensors small arrays; no model inference or downloads."""
import hashlib,json,subprocess,sys,tempfile
from pathlib import Path
import numpy as np
import safetensors
from safetensors.numpy import save_file
from safetensors import safe_open
from packreceipt.safetensors_index_review import review

def main():
    rows=[]
    with tempfile.TemporaryDirectory(prefix="shard-roster-") as tmp:
        d=Path(tmp)
        a=d/"model-00001-of-00002.safetensors";b=d/"model-00002-of-00002.safetensors";extra=d/"unindexed.safetensors"
        save_file({"first":np.arange(4,dtype=np.float32),"empty":np.empty((0,2),dtype=np.int32)},a)
        save_file({"second":np.arange(4,dtype=np.float32),"scalar":np.array(7,dtype=np.int64)},b)
        save_file({"spare":np.array([1],dtype=np.int32)},extra)
        original={"first":a.name,"empty":a.name,"second":b.name,"scalar":b.name}
        swapped={**original,"first":b.name,"second":a.name}
        absent={**original,"ghost":b.name}
        omitted={k:v for k,v in original.items() if k!="scalar"}
        for label,mapping,paths,size in [
            ("correct",original,[a,b],40),("equal_size_swapped",swapped,[a,b],40),
            ("missing_index_tensor",absent,[a,b],40),("omitted_tensor",omitted,[a,b],40),
            ("extra_shard",original,[a,b,extra],40),("missing_shard",original,[a],40),
            ("wrong_total",original,[a,b],41),("duplicate_tensor",original,[a,b],56)]:
            if label=="duplicate_tensor":
                save_file({"second":np.arange(4,dtype=np.float32),"scalar":np.array(7,dtype=np.int64),"first":np.arange(4,dtype=np.float32)},b)
            index=json.dumps({"metadata":{"total_size":size},"weight_map":mapping},sort_keys=True).encode()
            native=[]
            for path in paths:
                with safe_open(path,framework="numpy") as f:native.append({"shard":path.name,"keys":sorted(f.keys())})
            r=review(index,paths,hashlib.sha256(index).hexdigest())
            assert r["matches"]==(label=="correct")
            x=d/"index.json";x.write_bytes(index)
            p=subprocess.run([sys.executable,"-S","-B","-m","packreceipt.safetensors_index_review",str(x),"--require-index-sha256",hashlib.sha256(index).hexdigest(),*[z for path in paths for z in ("--shard",str(path))]],capture_output=True,timeout=20)
            assert p.returncode==int(not r["matches"]) and json.loads(p.stdout)==r
            rows.append({"case":label,"native_files_opened":native,"receipt":r,"exit":p.returncode})
    print(json.dumps({"safetensors":safetensors.__version__,"numpy":np.__version__,"cases":rows},sort_keys=True,indent=2))
if __name__=="__main__":main()
