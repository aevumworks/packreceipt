"""Bounded, read-only GGUF v3 little-endian declaration and tensor-range review."""
import argparse
from collections import defaultdict
import hashlib
import io
import json
import math
import os
from pathlib import Path
import struct
import sys

MAX_HEADER = 16 * 1024 * 1024
MAX_COUNT = 100_000
# GGUF metadata scalar codes; quantization layouts pinned to gguf 0.17.1.
TYPES = {0:"B",1:"b",2:"H",3:"h",4:"I",5:"i",6:"f",7:"B",10:"Q",11:"q",12:"d"}
QUANTS = {
    0:("F32",1,4),1:("F16",1,2),2:("Q4_0",32,18),3:("Q4_1",32,20),
    6:("Q5_0",32,22),7:("Q5_1",32,24),8:("Q8_0",32,34),9:("Q8_1",32,40),
    10:("Q2_K",256,84),11:("Q3_K",256,110),12:("Q4_K",256,144),
    13:("Q5_K",256,176),14:("Q6_K",256,210),15:("Q8_K",256,292),
    16:("IQ2_XXS",256,66),17:("IQ2_XS",256,74),18:("IQ3_XXS",256,98),
    19:("IQ1_S",256,50),20:("IQ4_NL",32,18),21:("IQ3_S",256,110),
    22:("IQ2_S",256,82),23:("IQ4_XS",256,136),24:("I8",1,1),
    25:("I16",1,2),26:("I32",1,4),27:("I64",1,8),28:("F64",1,8),
    29:("IQ1_M",256,56),30:("BF16",1,2),34:("TQ1_0",256,54),35:("TQ2_0",256,66)
}

class Parser:
    def __init__(self, stream, available):
        self.stream = stream
        self.limit = min(available, MAX_HEADER)
        self.pos = 0
    def advance(self, n):
        if not 0 <= n <= self.limit-self.pos:
            raise ValueError("truncated header or header budget exceeded")
        self.pos += n
    def take(self, n):
        self.advance(n)
        data = self.stream.read(n)
        if len(data) != n:
            raise ValueError("truncated header")
        return data
    def skip(self,n):
        self.advance(n)
        self.stream.seek(self.pos)
    def number(self, fmt):
        return struct.unpack("<"+fmt,self.take(struct.calcsize("<"+fmt)))[0]
    def string(self, decode=True, maximum=MAX_HEADER):
        n = self.number("Q")
        if n > maximum:
            raise ValueError("string budget exceeded")
        if decode:
            return self.take(n).decode("utf-8")
        self.skip(n)
        return None
    def value(self, t, keep):
        if t in TYPES:
            if keep:
                v = self.number(TYPES[t])
                if t == 7 and v not in (0,1):
                    raise ValueError("invalid selected boolean")
                return bool(v) if t == 7 else v
            self.skip(struct.calcsize("<"+TYPES[t]))
            return None
        if t == 8:
            return self.string(keep)
        if t == 9:
            elem, n = self.number("I"), self.number("Q")
            if n > 2_000_000:
                raise ValueError("array budget exceeded")
            if elem in TYPES:
                self.skip(n*struct.calcsize("<"+TYPES[elem]))
            elif elem == 8:
                for _ in range(n):
                    self.string(False)
            else:
                raise ValueError("unsupported metadata array element type")
            return {"array_count":n,"element_type":elem} if keep else None
        raise ValueError("unsupported metadata value type")

def inspect_stream(stream, available, file_size):
    if (type(available) is not int or type(file_size) is not int
            or not 0 < available <= file_size < 2**63):
        raise ValueError("invalid available/declared file size")
    stream.seek(0)
    p=Parser(stream,available)
    if p.take(4)!=b"GGUF" or p.number("I")!=3:
        raise ValueError("GGUF little-endian v3 required")
    n,k=p.number("Q"),p.number("Q")
    if not 1 <= n <= MAX_COUNT or k > MAX_COUNT:
        raise ValueError("tensor or metadata count outside budget")
    metadata={}; keys=set()
    selected={"general.architecture","general.file_type","general.alignment",
              "general.quantization_version","tokenizer.ggml.tokens","tokenizer.ggml.merges",
              "split.no","split.count","split.tensors.count"}
    suffixes=(".context_length",".block_count",".attention.head_count",
              ".attention.head_count_kv",".embedding_length")
    for _ in range(k):
        key=p.string(maximum=65536); t=p.number("I")
        if not key or "\0" in key or key in keys:
            raise ValueError("empty or duplicate metadata key")
        keys.add(key)
        if key in {"general.alignment","general.file_type","general.quantization_version"} and t!=4:
            raise ValueError("selected general integer must be uint32")
        if key=="general.architecture" and t!=8:
            raise ValueError("architecture must be a string")
        if key in {"tokenizer.ggml.tokens","tokenizer.ggml.merges"} and t!=9:
            raise ValueError("selected tokenizer declaration must be an array")
        if key in {"split.no","split.count"} and t!=2:
            raise ValueError("split index/count must be uint16")
        if key=="split.tensors.count" and t!=5:
            raise ValueError("split tensor count must be int32")
        keep=key in selected or key.endswith(suffixes)
        v=p.value(t,keep)
        if keep:
            if key in {"tokenizer.ggml.tokens","tokenizer.ggml.merges"} and v["element_type"]!=8:
                raise ValueError("selected tokenizer array must contain strings")
            if isinstance(v,float) and not math.isfinite(v):
                raise ValueError("nonfinite selected metadata")
            metadata[key]=v
    tensors=[]; names=set()
    types=defaultdict(lambda:{"count":0,"elements":0,"payload_bytes":0})
    for _ in range(n):
        name=p.string(maximum=65536)
        if not name or "\0" in name or name in names:
            raise ValueError("empty or duplicate tensor name")
        names.add(name)
        nd=p.number("I")
        if not 1 <= nd <= 4:
            raise ValueError("invalid tensor rank")
        dims=[p.number("Q") for _ in range(nd)]
        t,offset=p.number("I"),p.number("Q")
        if any(not d for d in dims) or t not in QUANTS:
            raise ValueError("invalid dimensions or unsupported quantization")
        label,block,byte=QUANTS[t]
        if dims[0]%block:
            raise ValueError("first dimension incompatible with quantization block")
        count=math.prod(dims)
        length=count//block*byte
        if length>file_size:
            raise ValueError("tensor exceeds declared file size")
        row={"name":name,"shape":dims,"type":label,"offset":offset,"length":length}
        tensors.append(row)
        v=types[label]; v["count"]+=1; v["elements"]+=count; v["payload_bytes"]+=length
    align=metadata.get("general.alignment",32)
    if type(align) is not int or not 1<=align<=4096 or align&(align-1):
        raise ValueError("unsupported alignment")
    start=(p.pos+align-1)//align*align
    if start>min(available,MAX_HEADER,file_size):
        raise ValueError("truncated header alignment")
    prev=0
    for row in sorted(tensors,key=lambda x:x["offset"]):
        off=row["offset"]; end=off+row["length"]
        if off%align or off<prev or start+end>file_size:
            raise ValueError("unaligned, overlapping or out-of-file tensor extent")
        prev=end
    stream.seek(0)
    header=stream.read(start)
    if len(header)!=start:
        raise ValueError("truncated header")
    payload=sum(v["payload_bytes"] for v in types.values())
    elements=sum(v["elements"] for v in types.values())
    return {"metadata":metadata,"header_bytes":start,"header_sha256":hashlib.sha256(header).hexdigest(),
            "file_size":file_size,"tensors":n,"metadata_entries":k,"types":dict(types),
            "declared_tensor_payload_bytes":payload,"declared_tensor_elements":elements,
            "declared_payload_bits_per_element":{"numerator":payload*8,"denominator":elements},
            "last_tensor_end":start+prev,"tail_bytes":file_size-start-prev,
            "tensor_declarations":tensors}

def inspect_bytes(data,file_size):
    return inspect_stream(io.BytesIO(data),len(data),file_size)

def inspect_file(path,*,declared_file_size=None,expected_header_sha256=None):
    with Path(path).open("rb") as stream:
        before=os.fstat(stream.fileno())
        size=before.st_size
        result=inspect_stream(stream,size,declared_file_size if declared_file_size is not None else size)
        after=os.fstat(stream.fileno())
        if (before.st_size,before.st_mtime_ns)!=(after.st_size,after.st_mtime_ns):
            raise ValueError("file changed during review")
    if declared_file_size is not None:
        if not expected_header_sha256 or size!=result["header_bytes"]:
            raise ValueError("header-only mode requires exact header file and independent pin")
        result["scope"]="header_only_declared_extent"
    else:
        result["scope"]="local_file_declared_extent"
    if expected_header_sha256 is not None and result["header_sha256"]!=expected_header_sha256:
        raise ValueError("header pin mismatch")
    return result

def add_arguments(p):
    p.add_argument("path",type=Path)
    p.add_argument("--declared-file-size",type=int,help="header-only snapshot mode; not evidence of payload possession")
    p.add_argument("--require-header-sha256")
    p.add_argument("--include-tensors",action="store_true")
def run_args(a):
    try:
        result=inspect_file(a.path,declared_file_size=a.declared_file_size,
                            expected_header_sha256=a.require_header_sha256)
        if not a.include_tensors:
            result.pop("tensor_declarations")
    except (OSError,ValueError,TypeError,OverflowError) as exc:
        print(f"Unable to review GGUF: {exc}",file=sys.stderr)
        return 2
    print(json.dumps(result,indent=2,sort_keys=True))
    return 0

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    add_arguments(p)
    return run_args(p.parse_args(argv))

if __name__=="__main__":
    raise SystemExit(main())
