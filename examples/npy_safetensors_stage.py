"""Stage one trusted finite numeric NPY tensor for delivery, without replacing files."""
import argparse
import hashlib
import io
import json
import math
import os
import struct
import tempfile
from pathlib import Path

from examples.safetensors_payload_receipt import capture, review

MAX_BYTES = 16 * 1024 * 1024
MAX_ELEMENTS = 2_000_000
PROFILES = {("i", 2): ("I16", "h"), ("i", 4): ("I32", "i"),
            ("i", 8): ("I64", "q"), ("f", 4): ("F32", "f"),
            ("f", 8): ("F64", "d")}


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def read_bounded(path):
    with path.open("rb") as file:
        raw = file.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("source budget")
    return raw


def stage(source, target, source_sha, name="values"):
    import numpy as np
    from safetensors.numpy import save_file, load_file
    source, target = Path(source), Path(target)
    if source.suffix != ".npy" or target.suffix != ".safetensors":
        raise ValueError("file type")
    if not name or name == "__metadata__" or len(name) > 256:
        raise ValueError("tensor name")
    raw = read_bounded(source)
    if digest(raw) != source_sha:
        raise ValueError("source pin")
    f = io.BytesIO(raw)
    version = np.lib.format.read_magic(f)
    readers = {(1, 0): np.lib.format.read_array_header_1_0,
               (2, 0): np.lib.format.read_array_header_2_0}
    if version not in readers:
        raise ValueError("unsupported NPY version")
    shape, fortran, dtype = readers[version](f)
    key = (dtype.kind, dtype.itemsize)
    if key not in PROFILES or dtype.fields is not None or len(shape) > 16:
        raise ValueError("unsupported dtype or rank")
    count = math.prod(shape)
    if (any(type(d) is not int or not 0 <= d <= MAX_ELEMENTS for d in shape)
            or count > MAX_ELEMENTS or len(raw) - f.tell() != count * dtype.itemsize):
        raise ValueError("source extent")
    a = np.frombuffer(raw, dtype=dtype, count=count, offset=f.tell()).reshape(
        shape, order="F" if fortran else "C")
    dtype_name, fmt = PROFILES[key]
    logical = hashlib.sha256()
    for idx in np.ndindex(shape):
        v = a[idx].item()
        if dtype.kind == "f" and not math.isfinite(v):
            raise ValueError("nonfinite values outside profile")
        logical.update(struct.pack("<" + fmt, v))
    expected = {name: dict(dtype=dtype_name, shape=list(shape), sha256=logical.hexdigest())}
    normal = np.array(a, dtype=dtype.newbyteorder("<"), order="C", copy=True)
    target = target.absolute()
    with tempfile.TemporaryDirectory(dir=target.parent) as directory:
        tmp = Path(directory) / "stage.safetensors"
        save_file({name: normal}, tmp)
        output = tmp.read_bytes()
        r = review(expected, capture(output))
        native = load_file(tmp)
        if (not r["accepted"] or set(native) != {name}
                or native[name].shape != shape or native[name].dtype != normal.dtype
                or native[name].tobytes(order="C") != normal.tobytes(order="C")):
            raise ValueError("delivery verification")
        if digest(read_bounded(source)) != source_sha:
            raise ValueError("source changed")
        os.link(tmp, target)  # same filesystem, fail rather than overwrite
    return dict(accepted=True, source_sha256=source_sha, output_sha256=digest(output),
                expected=expected, source_order="F" if fortran else "C")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source", type=Path)
    p.add_argument("target", type=Path)
    p.add_argument("--source-sha256", required=True)
    p.add_argument("--name", default="values")
    args = p.parse_args()
    try:
        result = stage(args.source, args.target, args.source_sha256, args.name)
    except (OSError, ValueError, TypeError, OverflowError, KeyError, ImportError):
        print(json.dumps({"accepted": False, "error": "invalid source, unavailable dependency, or delivery conflict"}))
        return 2
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
