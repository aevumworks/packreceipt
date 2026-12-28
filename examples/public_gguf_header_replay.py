"""Compare exact pinned public header declarations with native GGUFReader."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import gc
from examples.gguf_header_review import inspect_file,inspect_bytes,QUANTS

REVISION="91cad51170dc346986eccefdc2dd33a9da36ead9"
PINS={"q4_k_m":{"size":1117320736,"sha":"a963f9f316cd6835a531d7029b1877179e243be703cf9f924cdcddefe3dd4723"},
      "q8_0":{"size":1894532128,"sha":"ff9c09106337ff87344c6502a079ed492b0b9be32c9dd835dfebf061b8791f96"}}
HEADER_BYTES=5950496

def tensor(name,offset,dims=(4,),kind=0):
    n=name.encode()
    return struct.pack("<Q",len(n))+n+struct.pack("<I",len(dims))+struct.pack("<"+"Q"*len(dims),*dims)+struct.pack("<IQ",kind,offset)

def fixture(offset=32,*,second_name="b",second_dims=(4,),second_kind=0,tail=48):
    h=b"GGUF"+struct.pack("<IQQ",3,2,0)+tensor("a",0)+tensor(second_name,offset,second_dims,second_kind)
    h+=b"\0"*(-len(h)%32)
    return h+b"\0"*tail

def replay(root):
    from gguf import GGUFReader
    from gguf.constants import GGML_QUANT_SIZES
    actual={int(k):(k.name,*v) for k,v in GGML_QUANT_SIZES.items()}
    assert all(actual[k]==v for k,v in QUANTS.items())
    rows=[]
    with tempfile.TemporaryDirectory() as d:
        folder=Path(d)
        for variant,pin in PINS.items():
            path=root/(variant+".exact")
            if path.stat().st_size!=HEADER_BYTES:
                raise ValueError("wrong header-only file size")
            result=inspect_file(path,declared_file_size=pin["size"],expected_header_sha256=pin["sha"])
            # Sparse local file: only the exact public header; all tensor payload
            # extents are invented zero placeholders, never used for inference.
            sparse=folder/(variant+".sparse")
            with sparse.open("wb") as f:
                f.write(path.read_bytes()); f.truncate(pin["size"])
            reader=GGUFReader(sparse)
            native={t.name:{"name":t.name,"shape":[int(x) for x in t.shape],"type":t.tensor_type.name,
                       "offset":int(t.data_offset)-result["header_bytes"],"length":int(t.n_bytes)}
                    for t in reader.tensors}
            tensors=result.pop("tensor_declarations")
            expected={t["name"]:t for t in tensors}
            assert native==expected and len(native)==339
            del reader; gc.collect(); sparse.unlink()
            cli=subprocess.run([sys.executable,"-S","-B","-m","packreceipt","gguf-header-review",str(path),
                               "--declared-file-size",str(pin["size"]),"--require-header-sha256",pin["sha"]],
                               capture_output=True,text=True)
            assert cli.returncode==0 and json.loads(cli.stdout)==result
            result["native_tensor_declaration_matches"]=len(native)
            result["tensor_declarations_sha256"]=hashlib.sha256(json.dumps(tensors,sort_keys=True,separators=(",",":")).encode()).hexdigest()
            rows.append({"variant":variant,"result":result})
        synthetic=[]
        for name,off in (("complete",32),("overlap",0),("unaligned",17),("outside",64)):
            b=fixture(off); path=folder/(name+".gguf");path.write_bytes(b)
            try:
                reader=GGUFReader(path);native_readable=True;del reader
            except ValueError:
                native_readable=False
            try:
                inspect_bytes(b,len(b));structural=True
            except ValueError:
                structural=False
            cli=subprocess.run([sys.executable,"-S","-B","-m","packreceipt","gguf-header-review",str(path)],capture_output=True)
            assert cli.returncode==(0 if structural else 2)
            synthetic.append({"case":name,"native_readable":native_readable,"structural_pass":structural,"cli_exit":cli.returncode})
    assert [(x["native_readable"],x["structural_pass"]) for x in synthetic]==[(True,True),(True,False),(True,False),(False,False)]
    return {"repo":"Qwen/Qwen2.5-1.5B-Instruct-GGUF","revision":REVISION,
            "header_only_bytes_each":HEADER_BYTES,"official_native_package":"gguf==0.17.1",
            "models":rows,"invented_extent_controls":synthetic,
            "scope":"exact headers and sparse placeholder metadata; no genuine tensor payload validation or inference"}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("header_dir",type=Path)
    print(json.dumps(replay(p.parse_args().header_dir),indent=2,sort_keys=True))
