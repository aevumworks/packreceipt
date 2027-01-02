#!/usr/bin/env python3
"""Read-only, stdlib-only receipt for one trusted numeric NPY -> Safetensors."""
import argparse
import ast
import hashlib
import itertools
import json
import math
from pathlib import Path

MAX_BYTES = 16 * 1024 * 1024
MAX_HEADER = 10_000
MAX_ELEMENTS = 2_000_000
PROFILES = {"i2": ("I16", 2), "i4": ("I32", 4), "i8": ("I64", 8),
            "f4": ("F32", 4), "f8": ("F64", 8)}


def read(path, limit):
    with Path(path).open("rb") as f:
        raw = f.read(limit + 1)
    if len(raw) > limit:
        raise ValueError("file budget")
    return raw


def unique(pairs):
    result = {}
    for k, v in pairs:
        if k in result:
            raise ValueError("duplicate header key")
        result[k] = v
    return result


def valid_shape(shape):
    return (len(shape) <= 16 and all(type(n) is int and 0 <= n <= MAX_ELEMENTS
                                     for n in shape) and math.prod(shape) <= MAX_ELEMENTS)


def source_receipt(raw):
    if len(raw) < 10 or raw[:6] != b"\x93NUMPY":
        raise ValueError("NPY magic")
    version = raw[6:8]
    if version == b"\x01\x00":
        start = 10
    elif version == b"\x02\x00":
        start = 12
    else:
        raise ValueError("NPY version")
    length = int.from_bytes(raw[8:start], "little")
    end = start + length
    if not 1 <= length <= MAX_HEADER or end > len(raw) or raw[end-1:end] != b"\n":
        raise ValueError("NPY header")
    node = ast.parse(raw[start:end].decode("latin1").strip(), mode="eval").body
    if not isinstance(node, ast.Dict):
        raise ValueError("NPY header dictionary")
    header = unique([(ast.literal_eval(k), ast.literal_eval(v))
                     for k, v in zip(node.keys, node.values)])
    if set(header) != {"descr", "shape", "fortran_order"}:
        raise ValueError("NPY header membership")
    descr, shape, order = header["descr"], header["shape"], header["fortran_order"]
    if (type(descr) is not str or len(descr) != 3 or descr[0] not in "<>"
            or descr[1:] not in PROFILES or type(shape) is not tuple
            or not valid_shape(shape) or type(order) is not bool):
        raise ValueError("unsupported numeric profile")
    dtype, width = PROFILES[descr[1:]]
    count = math.prod(shape)
    if len(raw) - end != count * width:
        raise ValueError("NPY payload extent")
    payload = memoryview(raw)[end:]
    # Convert only logical index order and byte order; never round values.
    if order:
        strides = [1]
        for n in shape[:-1]:
            strides.append(strides[-1] * n)
        offsets = (sum(i*s for i, s in zip(idx, strides))
                   for idx in itertools.product(*(range(n) for n in shape))) if count else iter(())
    else:
        offsets = range(count)
    h = hashlib.sha256()
    for item in offsets:
        b = bytes(payload[item*width:(item+1)*width])
        if descr[0] == ">":
            b = b[::-1]
        if dtype in ("F32", "F64"):
            bits = int.from_bytes(b, "little")
            exp_mask = 0x7f800000 if width == 4 else 0x7ff0000000000000
            if bits & exp_mask == exp_mask:
                raise ValueError("nonfinite")
        h.update(b)
    return {"dtype": dtype, "shape": list(shape), "sha256": h.hexdigest()}


def delivered_receipt(raw, name):
    if len(raw) < 10:
        raise ValueError("Safetensors size")
    length = int.from_bytes(raw[:8], "little")
    end = 8 + length
    if not 2 <= length <= MAX_HEADER or end > len(raw):
        raise ValueError("Safetensors header")
    header = json.loads(raw[8:end].decode("utf-8"), object_pairs_hook=unique)
    if type(header) is not dict:
        raise ValueError("Safetensors dictionary")
    meta = header.pop("__metadata__", {})
    if (type(meta) is not dict or any(type(v) is not str for v in meta.values())
            or set(header) != {name}):
        raise ValueError("Safetensors roster")
    t = header[name]
    if type(t) is not dict or set(t) != {"dtype", "shape", "data_offsets"}:
        raise ValueError("Safetensors tensor")
    widths = dict(PROFILES.values())
    dtype, shape, offsets = t["dtype"], t["shape"], t["data_offsets"]
    if (type(dtype) is not str or dtype not in widths or type(shape) is not list
            or not valid_shape(shape) or type(offsets) is not list
            or len(offsets) != 2 or any(type(i) is not int for i in offsets)):
        raise ValueError("Safetensors numeric profile")
    payload = memoryview(raw)[end:]
    if offsets != [0, len(payload)] or len(payload) != math.prod(shape) * widths[dtype]:
        raise ValueError("Safetensors payload extent")
    return {"dtype": dtype, "shape": shape, "sha256": hashlib.sha256(payload).hexdigest()}


def verify(source, target, pin, name="values"):
    if not name or name == "__metadata__" or len(name) > 256:
        raise ValueError("tensor name")
    raw = read(source, MAX_BYTES)
    sha = hashlib.sha256(raw).hexdigest()
    if sha != pin:
        raise ValueError("source pin")
    output = read(target, MAX_BYTES + MAX_HEADER + 8)
    expected = source_receipt(raw)
    observed = delivered_receipt(output, name)
    return {"accepted": expected == observed, "source_sha256": sha,
            "output_sha256": hashlib.sha256(output).hexdigest(),
            "expected": expected, "observed": observed}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source")
    p.add_argument("target")
    p.add_argument("--source-sha256", required=True)
    p.add_argument("--name", default="values")
    a = p.parse_args()
    try:
        r = verify(a.source, a.target, a.source_sha256, a.name)
    except (OSError, ValueError, TypeError, KeyError, SyntaxError, RecursionError, OverflowError):
        print(json.dumps({"accepted": False, "error": "invalid or unavailable evidence"}))
        return 2
    print(json.dumps(r, sort_keys=True))
    return int(not r["accepted"])


if __name__ == "__main__":
    raise SystemExit(main())
