"""Produce a narrow cubic translation retime from independently pinned local GLB bytes."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import struct
import sys
import tempfile
from examples.gltf_cubic_translation_review import controls, parse, LIMIT


def retime(raw, pin, target_times, tolerance):
    if not isinstance(pin,str) or hashlib.sha256(raw).hexdigest()!=pin:
        raise ValueError("approved pin")
    times, old = parse(raw, pin)
    if (not isinstance(target_times, list) or len(target_times) != len(times)
            or any(type(t) not in (int, float) or not 0 <= t <= 1e6 for t in target_times)
            or any(a >= b for a,b in zip(target_times,target_times[1:]))
            or type(tolerance) not in (int,float) or not 0 <= tolerance <= .01):
        raise ValueError("explicit bounded schedule and tolerance required")
    encoded_times = struct.pack("<"+"f"*len(times), *target_times)
    if list(struct.unpack("<"+"f"*len(times), encoded_times)) != target_times:
        raise ValueError("target times must be exactly representable in float32")
    values = list(old)
    for i, (a,b) in enumerate(zip(times,times[1:])):
        scale = (b-a)/(target_times[i+1]-target_times[i])
        for j in (3*i+2,3*(i+1)):
            values[j] = tuple(v*scale for v in old[j])
    if any(not math.isfinite(v) or abs(v)>1e6 for row in values for v in row):
        raise ValueError("retimed tangent outside supported bounds")
    data = encoded_times + b"".join(struct.pack("<3f",*row) for row in values)
    size = struct.unpack_from("<I",raw,12)[0]
    doc = json.loads(raw[20:20+size])
    doc["accessors"][0]["min"] = [target_times[0]]
    doc["accessors"][0]["max"] = [target_times[-1]]
    # If present, output accessor extrema describe the changed tangent values too.
    rounded = list(struct.iter_unpack("<3f", data[len(encoded_times):]))
    for name, op in (("min", min), ("max", max)):
        if name in doc["accessors"][1]:
            doc["accessors"][1][name] = [op(row[i] for row in rounded) for i in range(3)]
    header = json.dumps(doc, ensure_ascii=False, separators=(",",":")).encode("utf8")
    header += b" " * (-len(header)%4)
    result = (struct.pack("<4sII",b"glTF",2,28+len(header)+len(data))
              + struct.pack("<II",len(header),0x4e4f534a)+header
              + struct.pack("<II",len(data),0x004e4942)+data)
    new_times, new_values = parse(result)
    if new_times != target_times:
        raise ValueError("output key schedule differs")
    error = max(abs(x-y) for a,b in zip(controls(times,old),controls(new_times,new_values))
                for p,q in zip(a,b) for x,y in zip(p,q))
    if error > tolerance:
        raise ValueError("output control points exceed approved tolerance")
    return result



def publish_new(destination, data):
    """Stage complete local bytes then install a new name without clobbering."""
    path = Path(destination)
    fd, staged = tempfile.mkstemp(prefix=".retime-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        # A hard-link installation refuses an existing destination, including
        # a concurrent creator; temporary and final names share one filesystem.
        os.link(staged, path)
    finally:
        os.unlink(staged)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("approved",type=Path)
    p.add_argument("--require-approved-sha256",required=True)
    p.add_argument("--expected-times",required=True)
    p.add_argument("--tolerance",type=float,required=True)
    p.add_argument("--out",type=Path,help="publish a new local file without replacing any existing path")
    a=p.parse_args()
    try:
        with a.approved.open("rb") as inp:
            raw=inp.read(LIMIT+1)
        if hashlib.sha256(raw).hexdigest()!=a.require_approved_sha256:
            raise ValueError("approved pin")
        result=retime(raw,a.require_approved_sha256,json.loads(a.expected_times),a.tolerance)
        if a.out is not None:
            publish_new(a.out,result)
    except (OSError,ValueError,KeyError,TypeError,IndexError,OverflowError,struct.error,RecursionError):
        p.exit(2,"retime evidence unavailable\n")
    if a.out is None:
        sys.stdout.buffer.write(result)
    else:
        print(json.dumps({"published":True,"sha256":hashlib.sha256(result).hexdigest(),"bytes":len(result)},sort_keys=True))
    return 0


if __name__=="__main__":
    raise SystemExit(main())
