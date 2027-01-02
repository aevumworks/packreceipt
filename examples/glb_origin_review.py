"""Exact world-origin acceptance for translation-only GLB scene nodes."""
import argparse
from decimal import Decimal
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import struct
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from glb_mesh_roster_review import MAX,names,unique


def vector(value):
    if type(value) is not list or len(value)!=3:raise ValueError("3 coordinates required")
    result=[]
    for x in value:
        if type(x) not in (int,Decimal):raise ValueError("finite decimal coordinate")
        if type(x) is Decimal:
            if not x.is_finite() or abs(x.as_tuple().exponent)>30 or len(x.as_tuple().digits)>40:
                raise ValueError("coordinate budget")
        if abs(x)>10**12:raise ValueError("coordinate magnitude")
        result.append(Fraction(x))
    return tuple(result)


def origins(raw):
    names(raw)  # validate explicit scene, graph, mesh identities first
    size=struct.unpack_from("<I",raw,12)[0]
    doc=json.loads(raw[20:20+size],parse_float=Decimal,object_pairs_hook=unique)
    nodes=doc["nodes"]
    work=[(i,(Fraction(0),)*3) for i in doc["scenes"][doc["scene"]]["nodes"]]
    result={}
    while work:
        i,parent=work.pop();node=nodes[i]
        if any(k in node for k in ("matrix","rotation","scale","skin")):
            raise ValueError("translation-only static node profile")
        if "extensions" in node:raise ValueError("node extensions not reviewed")
        local=vector(node.get("translation",[0,0,0]))
        world=tuple(a+b for a,b in zip(parent,local))
        if "mesh" in node:result[node["name"]]=world
        work.extend((child,world) for child in node.get("children",[]))
    if doc.get("animations"):raise ValueError("animated nodes not reviewed")
    return result


def review(raw,approved):
    if type(approved) is not dict or any(not k for k in approved):raise ValueError("named origin map")
    expected={k:vector(v) for k,v in approved.items()}
    actual=origins(raw)
    missing=sorted(expected.keys()-actual.keys());extra=sorted(actual.keys()-expected.keys())
    changed=sorted(k for k in expected.keys()&actual.keys() if expected[k]!=actual[k])
    return dict(accepted=not(missing or extra or changed),missing=missing,extra=extra,changed=changed,
                count=len(actual))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("approved");p.add_argument("glb");p.add_argument("--approved-sha256",required=True)
    a=p.parse_args()
    try:
        with Path(a.approved).open("rb") as f:r=f.read(1024*1024+1)
        if len(r)>1024*1024 or hashlib.sha256(r).hexdigest()!=a.approved_sha256:raise ValueError("pin")
        with Path(a.glb).open("rb") as f:raw=f.read(MAX+1)
        result=review(raw,json.loads(r,parse_float=Decimal,object_pairs_hook=unique))
    except (OSError,ValueError,TypeError,KeyError,AttributeError,struct.error,RecursionError,OverflowError):
        print(json.dumps({"accepted":False,"error":"invalid or unavailable evidence"}));return 2
    print(json.dumps(result,sort_keys=True));return int(not result["accepted"])

if __name__=="__main__":raise SystemExit(main())
