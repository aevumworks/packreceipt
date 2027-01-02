"""Native synthetic NumPy layout serialization and logical little-endian value receipt."""
import hashlib,itertools,json,struct,tempfile
from pathlib import Path
import numpy as np
import safetensors
from safetensors.numpy import save,save_file,load,load_file
from examples.safetensors_payload_receipt import capture,review

FORMATS={"int16":"h","int32":"i","int64":"q","float32":"f","float64":"d"}

def logical_bytes(a):
    # Independent row-major scalar enumeration, not an array buffer.
    return b"".join(struct.pack("<"+FORMATS[a.dtype.name],a[i].item()) for i in np.ndindex(a.shape))

def normalize(a):
    return np.array(a,dtype=a.dtype.newbyteorder("<"),order="C",copy=True)

def layouts(dtype):
    # All views fit entirely in a synthetic sufficiently large backing allocation;
    # no negative stride or out-of-allocation pointer experiments.
    backing=np.arange(128,dtype=dtype)
    base=backing[:24].reshape(4,6)
    yield "contiguous",base
    yield "fortran",np.asfortranarray(base)
    yield "transpose",base.T
    yield "column-stride",base[:,::2]
    yield "row-crop",base[:,1:5]
    yield "scalar",np.array(7,dtype=dtype)
    yield "empty",base[:0]

def file_payload(raw):
    length=int.from_bytes(raw[:8],"little");header=json.loads(raw[8:8+length]);start,end=header["weight"]["data_offsets"]
    return raw[8+length+start:8+length+end],header["weight"]["shape"]

def run():
    rows=[]
    with tempfile.TemporaryDirectory() as td:
        p=Path(td)/"actual.safetensors"
        for dtype in ("<i2","<i4","<i8","<f4",">i4",">f4"):
            for name,a in layouts(dtype):
                expected=logical_bytes(a)
                original=a.copy()
                for mode in ("memory","file"):
                    def encode(x):
                        if mode=="memory":
                            raw=save({"weight":x});return raw,load(raw)["weight"]
                        save_file({"weight":x},str(p));return p.read_bytes(),load_file(str(p))["weight"]
                    raw,loaded=encode(a);pay,shape=file_payload(raw)
                    normalized=normalize(a);fixed,fixed_loaded=encode(normalized);fpay,fshape=file_payload(fixed)
                    raw_ok=pay==expected and logical_bytes(loaded)==expected and shape==list(a.shape)
                    fixed_ok=fpay==expected and logical_bytes(fixed_loaded)==expected and fshape==list(a.shape)
                    dtype_code={"int16":"I16","int32":"I32","int64":"I64","float32":"F32","float64":"F64"}[a.dtype.name]
                    plan={"weight":dict(dtype=dtype_code,shape=list(a.shape),sha256=hashlib.sha256(expected).hexdigest())}
                    assert review(plan,capture(raw))["accepted"]==raw_ok and review(plan,capture(fixed))["accepted"]==fixed_ok
                    assert fixed_ok and np.array_equal(a,original)
                    rows.append(dict(dtype=dtype,layout=name,mode=mode,shape=list(a.shape),raw_matches=raw_ok,normalized_matches=fixed_ok))
    return dict(safetensors=safetensors.__version__,numpy=np.__version__,observations=rows)
if __name__=="__main__":print(json.dumps(run(),sort_keys=True,separators=(",",":")))
