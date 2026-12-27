"""Compare explicit external initializer ranges of identical trusted ONNX graphs."""
import argparse
from collections import defaultdict
import hashlib
import json
import math
import os
from pathlib import Path
import re
import stat

MAX_GRAPH = 16 * 1024 * 1024
MAX_RANGES = 4096
MAX_SELECTED_BYTES = 512 * 1024 * 1024
MAX_METADATA_DECLARED_BYTES = 16 * 1024 ** 4
LOCATION = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}\Z")
DECIMAL = re.compile(r"(?:0|[1-9][0-9]{0,18})\Z")


def signature(info):
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def graph_bytes(path):
    before = path.lstat()
    if (not stat.S_ISREG(before.st_mode) or before.st_size > MAX_GRAPH
            or getattr(before,"st_file_attributes",0)&getattr(stat,"FILE_ATTRIBUTE_REPARSE_POINT",0)):
        raise ValueError("ordinary bounded graph required")
    with path.open("rb") as stream:
        if signature(os.fstat(stream.fileno())) != signature(before):
            raise ValueError("graph changed")
        data = stream.read(MAX_GRAPH+1)
        if signature(os.fstat(stream.fileno())) != signature(before):
            raise ValueError("graph changed")
    if len(data) != before.st_size or signature(path.lstat()) != signature(before):
        raise ValueError("graph changed")
    return data


def declarations(data, *, selected_byte_budget=MAX_SELECTED_BYTES):
    import onnx
    model = onnx.load_model_from_string(data)
    graph = model.graph
    # Explicit narrow scope: no nested graph, external tensor attributes,
    # sparse initializers or functions that could hide external tensors.
    if model.functions or model.training_info or graph.sparse_initializer:
        raise ValueError("unsupported graph structure")
    for node in graph.node:
        for attr in node.attribute:
            if attr.HasField("g") or attr.graphs or attr.HasField("sparse_tensor") or attr.sparse_tensors:
                raise ValueError("unsupported sparse or nested graph attribute")
            inline=[attr.t] if attr.HasField("t") else []
            inline.extend(attr.tensors)
            if any(t.data_location==onnx.TensorProto.EXTERNAL or t.external_data for t in inline):
                raise ValueError("unsupported external tensor attribute")
    names=[tensor.name for tensor in graph.initializer]
    if len(set(names))!=len(names) or not all(names):
        raise ValueError("ambiguous initializer names")
    found = {}
    for tensor in graph.initializer:
        if tensor.data_location != onnx.TensorProto.EXTERNAL and not tensor.external_data:
            continue
        if tensor.data_location != onnx.TensorProto.EXTERNAL or tensor.raw_data:
            raise ValueError("inconsistent external declaration")
        fields = {}
        for field in tensor.external_data:
            if field.key in fields:
                raise ValueError("duplicate external metadata key")
            fields[field.key] = field.value
        if set(fields) != {"location","offset","length"}:
            raise ValueError("explicit location, offset and length required")
        loc, off, size = (fields[k] for k in ("location","offset","length"))
        if (not LOCATION.fullmatch(loc) or loc.endswith(".")
                or loc.split(".",1)[0].upper() in {"CON","PRN","AUX","NUL",*(f"COM{i}" for i in range(1,10)),*(f"LPT{i}" for i in range(1,10))}
                or not DECIMAL.fullmatch(off) or not DECIMAL.fullmatch(size)):
            raise ValueError("ordinary basename and decimal range required")
        start, length = int(off), int(size)
        if not length or start+length >= 2**63:
            raise ValueError("invalid external range")
        if not tensor.name or len(tensor.name)>1024 or tensor.name in found:
            raise ValueError("ambiguous external tensor name")
        found[tensor.name]=(loc,start,length)
    if not found or len(found)>MAX_RANGES or sum(v[2] for v in found.values())>selected_byte_budget:
        raise ValueError("external range count or selected byte budget")
    return found


def observe(root, ranges):
    by_file=defaultdict(list)
    observations={}
    for name,(loc,start,length) in ranges.items():
        by_file[loc].append((name,start,length))
    for loc, items in by_file.items():
        path=root/loc
        try:
            before=path.lstat()
        except FileNotFoundError:
            observations.update({name:{"status":"missing"} for name,_,_ in items})
            continue
        if not stat.S_ISREG(before.st_mode) or getattr(before,"st_file_attributes",0)&getattr(stat,"FILE_ATTRIBUTE_REPARSE_POINT",0):
            raise ValueError("ordinary local external file required")
        with path.open("rb") as stream:
            if signature(os.fstat(stream.fileno())) != signature(before):
                raise ValueError("external file changed")
            for name,start,length in items:
                if start+length>before.st_size:
                    observations[name]={"status":"truncated"}
                    continue
                stream.seek(start)
                remaining=length
                digest=hashlib.sha256()
                while remaining:
                    chunk=stream.read(min(remaining,1024*1024))
                    if not chunk:raise ValueError("external file changed")
                    digest.update(chunk);remaining-=len(chunk)
                observations[name]={"status":"present","sha256":digest.hexdigest()}
            if signature(os.fstat(stream.fileno()))!=signature(before):
                raise ValueError("external file changed")
        if signature(path.lstat())!=signature(before):
            raise ValueError("external file changed")
    return observations


def compare(approved,delivered):
    a,b=Path(approved),Path(delivered)
    left,right=graph_bytes(a),graph_bytes(b)
    result={"scope":"identical_graph_explicit_root_initializer_ranges",
            "graph_matches":left==right,
            "approved_graph_sha256":hashlib.sha256(left).hexdigest(),
            "delivered_graph_sha256":hashlib.sha256(right).hexdigest()}
    if left!=right:
        return {**result,"matches":False,"ranges":None}
    ranges=declarations(left)
    reference=observe(a.parent,ranges)
    if any(x["status"]!="present" for x in reference.values()):
        raise ValueError("approved external ranges unavailable")
    actual=observe(b.parent,ranges)
    results={}
    for name,(loc,start,length) in sorted(ranges.items()):
        x,y=reference[name],actual[name]
        status=y["status"] if y["status"]!="present" else "match" if x==y else "different"
        results[name]={"location":loc,"offset":start,"length":length,"status":status,
                       "approved_sha256":x["sha256"],"delivered_sha256":y.get("sha256")}
    return {**result,"matches":all(v["status"]=="match" for v in results.values()),"ranges":results}


# Only ordinary fixed-width numeric types; packed, string, complex and
# untested encodings are not guessed.
FIXED_WIDTH={"FLOAT":4,"DOUBLE":8,"FLOAT16":2,"BFLOAT16":2,
             "INT8":1,"UINT8":1,"INT16":2,"UINT16":2,
             "INT32":4,"UINT32":4,"INT64":8,"UINT64":8}


def shape_length_report(path):
    """Metadata-only comparison; the external file may not exist."""
    import onnx
    data=graph_bytes(Path(path))
    ranges=declarations(data, selected_byte_budget=MAX_METADATA_DECLARED_BYTES)
    model=onnx.load_model_from_string(data)
    results={}
    for tensor in model.graph.initializer:
        if tensor.name not in ranges:
            continue
        dtype=onnx.TensorProto.DataType.Name(tensor.data_type)
        dims=list(tensor.dims)
        if dtype not in FIXED_WIDTH or len(dims)>32 or any(d<=0 for d in dims):
            raise ValueError("unsupported fixed-width tensor shape")
        expected=math.prod(dims)*FIXED_WIDTH[dtype]
        if expected>MAX_METADATA_DECLARED_BYTES:
            raise ValueError("expected tensor byte budget")
        actual=ranges[tensor.name][2]
        results[tensor.name]={"dtype":dtype,"shape":dims,"declared_length":actual,
                              "expected_length":expected,"matches":expected==actual}
    if set(results)!=set(ranges):
        raise ValueError("ambiguous tensor roster")
    locations={}
    for loc,start,length in ranges.values():
        info=locations.setdefault(loc,{"range_count":0,"declared_bytes_sum":0,"max_end":0})
        info["range_count"]+=1
        info["declared_bytes_sum"]+=length
        info["max_end"]=max(info["max_end"],start+length)
    return {"scope":"explicit_fixed_width_root_initializer_lengths_only",
            "graph_sha256":hashlib.sha256(data).hexdigest(),
            "matches":all(row["matches"] for row in results.values()),
            "external_files_read":False,"locations":locations,"ranges":results}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("approved",type=Path)
    parser.add_argument("delivered",type=Path,nargs="?")
    parser.add_argument("--shape-only",action="store_true",help="explicit fixed-width lengths, no external files opened")
    args=parser.parse_args()
    try:
        if args.shape_only:
            if args.delivered is not None:raise ValueError("shape-only requires a single model")
            result=shape_length_report(args.approved)
        else:
            if args.delivered is None:raise ValueError("range comparison requires approved and delivered graph")
            result=compare(args.approved,args.delivered)
    except Exception:
        # Invalid protobuf, unsupported structure, optional dependency,
        # or changing/missing approved evidence are not a match.
        parser.exit(2,"ONNX external range evidence unavailable\n")
    print(json.dumps(result,sort_keys=True))
    return int(not result["matches"])


if __name__=="__main__":raise SystemExit(main())
