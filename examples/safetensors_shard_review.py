"""Check a trusted local sharded checkpoint against its approved weight_map."""
import argparse
import json
from pathlib import Path
import re
import sys

MAX_JSON = 8*1024*1024
MAX_HEADER = 8*1024*1024
MAX_KEYS = 100000
MAX_SHARDS = 1024
SHARD = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,239}\.safetensors\Z")


def unique(pairs):
    result={}
    for k,v in pairs:
        if k in result:
            raise ValueError("duplicate index JSON key")
        result[k]=v
    return result


def expected(index):
    with Path(index).open("rb") as f:
        data=f.read(MAX_JSON+1)
    if len(data)>MAX_JSON:
        raise ValueError("index too large")
    parsed=json.loads(data.decode("utf-8"),object_pairs_hook=unique)
    if not isinstance(parsed,dict) or not isinstance(parsed.get("weight_map"),dict):
        raise ValueError("missing weight_map")
    weights=parsed["weight_map"]
    if not 1<=len(weights)<=MAX_KEYS:
        raise ValueError("unsupported weight count")
    out={}
    for key, shard in weights.items():
        if not key or not isinstance(shard,str) or not SHARD.fullmatch(shard):
            raise ValueError("requires flat ordinary shard filenames")
        out.setdefault(shard,set()).add(key)
    if len(out)>MAX_SHARDS or len({s.casefold() for s in out})!=len(out):
        raise ValueError("unsupported shard count or ambiguous filename")
    return out


def keys(path):
    from safetensors import safe_open
    if path.is_symlink() or not path.is_file():
        raise ValueError("expected ordinary shard file")
    with path.open("rb") as f:
        prefix=f.read(8)
        if len(prefix)!=8 or not 2<=int.from_bytes(prefix,"little")<=MAX_HEADER:
            raise ValueError("missing or oversized header")
    with safe_open(str(path),framework="np") as f:
        names=f.keys()
        if len(names)>MAX_KEYS:
            raise ValueError("too many tensors")
        return set(names)


def review(index,root):
    plan=expected(index)
    root=Path(root)
    if root.is_symlink() or not root.is_dir():
        raise ValueError("expected ordinary shard directory")
    actual={p.name for p in root.iterdir() if p.name.endswith(".safetensors")}
    missing=sorted(plan.keys()-actual)
    extra=sorted(actual-plan.keys())
    changes=[]
    total=0
    for name in sorted(plan.keys() & actual):
        names=keys(root/name)
        total+=len(names)
        if total>MAX_KEYS:
            raise ValueError("too many observed tensors")
        if names!=plan[name]:
            changes.append({"shard":name,"missing_tensors":sorted(plan[name]-names),
                            "unexpected_tensors":sorted(names-plan[name])})
    return {"scope":"flat_sharded_safetensors_index_membership",
            "matches":not (missing or extra or changes),
            "expected_shards":len(plan),"expected_tensors":sum(map(len,plan.values())),
            "observed_tensors_in_declared_present_shards":total,
            "missing_shards":missing,"extra_shards":extra,"changed_shards":changes}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("index",type=Path);p.add_argument("received",type=Path)
    a=p.parse_args()
    try:
        from safetensors import SafetensorError
    except ImportError:
        p.exit(2,"optional safetensors unavailable\n")
    try:
        result=review(a.index,a.received)
    except (OSError, ValueError, ImportError, SafetensorError, RecursionError) as exc:
        print(f"shard review unavailable: {exc}",file=sys.stderr);return 2
    print(json.dumps(result,indent=2,ensure_ascii=False))
    return 0 if result["matches"] else 1


if __name__=="__main__":
    raise SystemExit(main())
