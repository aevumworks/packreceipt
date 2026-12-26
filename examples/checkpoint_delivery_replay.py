"""Replay three complementary checkpoint acceptance boundaries, offline."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

PACK_ROOT = Path(__file__).resolve().parents[1]
NAMES = ("model-00001-of-00002.safetensors", "model-00002-of-00002.safetensors")
KEYS = ("layer.a", "layer.b")


def command(root,*args):
    result=subprocess.run([sys.executable,*map(str,args)],cwd=root,
                          capture_output=True,text=True)
    if result.returncode not in (0,1,2):
        raise RuntimeError(result.stderr or f"unexpected exit {result.returncode}")
    return result.returncode


def replay(batch_root):
    import numpy as np
    import safetensors
    from safetensors.numpy import save_file
    batch_root=Path(batch_root).resolve()
    if not (batch_root/"examples/safetensors_schema_receipt.py").is_file():
        raise ValueError("expected BatchReceipt source with schema example")
    approved=[np.arange(4,dtype=np.float32),np.arange(4,dtype=np.float32)+10]
    cases={
        "exact": (KEYS, approved, (0,0,0)),
        "swapped_assignment": (KEYS[::-1], approved[::-1], (1,1,1)),
        "changed_dtype": (KEYS, [approved[0].astype(np.int32),approved[1]], (0,1,1)),
        "changed_values": (KEYS, [approved[0]+1,approved[1]], (0,0,1)),
    }
    rows=[]
    with tempfile.TemporaryDirectory(prefix="checkpoint-receipt-") as td:
        root=Path(td)
        sender=root/"sender";sender.mkdir()
        index=sender/"model.safetensors.index.json"
        index.write_text(json.dumps({"weight_map":dict(zip(KEYS,NAMES))}),encoding="utf-8")
        for name,key,data in zip(NAMES,KEYS,approved):
            save_file({key:data},str(sender/name))
        sizes=[(sender/n).stat().st_size for n in NAMES]
        receipt=root/"approved.json"
        if command(PACK_ROOT,"-m","packreceipt","scan",sender,"--out",receipt)!=0:
            raise RuntimeError("sender receipt failed")
        pin=hashlib.sha256(receipt.read_bytes()).hexdigest()
        for case,(keys,arrays,want) in cases.items():
            stage=root/case;stage.mkdir()
            (stage/index.name).write_bytes(index.read_bytes())
            for name,key,data in zip(NAMES,keys,arrays):
                save_file({key:data},str(stage/name))
            if [(stage/n).stat().st_size for n in NAMES]!=sizes:
                raise RuntimeError("fixture sizes changed")
            membership=command(PACK_ROOT,"examples/safetensors_shard_review.py",index,stage)
            schemas=[command(batch_root,"-m","examples.safetensors_schema_receipt",sender/n,stage/n) for n in NAMES]
            byte_receipt=command(PACK_ROOT,"-m","packreceipt","verify",receipt,stage,
                                 "--require-manifest-sha256",pin,"--html",root/(case+".html"))
            actual=(membership,max(schemas),byte_receipt)
            if actual!=want:
                raise RuntimeError(f"{case}: expected {want}, received {actual}")
            rows.append({"case":case,"sizes":sizes,"shard_membership_exit":membership,
                         "schema_exits":schemas,"pinned_bytes_exit":byte_receipt})
    return {"safetensors":safetensors.__version__,"numpy":np.__version__,"cases":rows}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--batchreceipt-dir",type=Path,required=True)
    a=p.parse_args()
    print(json.dumps(replay(a.batchreceipt_dir),indent=2))


if __name__=="__main__":
    main()
