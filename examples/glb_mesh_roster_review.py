"""Review named mesh nodes reachable from an explicit default GLB scene."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

MAX=64*1024*1024

def unique(pairs):
    out={}
    for k,v in pairs:
        if k in out:raise ValueError("duplicate field")
        out[k]=v
    return out

def names(raw):
    if len(raw)<20 or len(raw)>MAX:raise ValueError("GLB size")
    magic,version,length=struct.unpack_from("<4sII",raw)
    size,kind=struct.unpack_from("<I4s",raw,12)
    if magic!=b"glTF" or version!=2 or length!=len(raw) or kind!=b"JSON" or size%4 or size>len(raw)-20:
        raise ValueError("GLB header")
    doc=json.loads(raw[20:20+size],object_pairs_hook=unique)
    if doc.get("asset",{}).get("version")!="2.0":raise ValueError("asset version")
    nodes=doc["nodes"];scenes=doc["scenes"];meshes=doc["meshes"];scene=doc["scene"]
    if type(nodes) is not list or type(scenes) is not list or type(meshes) is not list or type(scene) is not int or not 0<=scene<len(scenes):
        raise ValueError("explicit scene")
    if len(nodes)>100000:raise ValueError("node budget")
    roots=scenes[scene]["nodes"]
    if type(roots) is not list:raise ValueError("scene roots")
    work=list(roots);seen=set();roster=set()
    while work:
        i=work.pop()
        if type(i) is not int or not 0<=i<len(nodes) or i in seen:raise ValueError("invalid or shared node")
        seen.add(i);node=nodes[i];children=node.get("children",[])
        if type(children) is not list:raise ValueError("children")
        work.extend(children)
        if "mesh" in node:
            m=node["mesh"];name=node.get("name")
            if type(m) is not int or not 0<=m<len(meshes) or type(name) is not str or not name or name in roster:
                raise ValueError("unique named mesh instance required")
            roster.add(name)
    return roster

def review(raw,expected):
    actual=names(raw)
    return dict(accepted=actual==expected,actual_count=len(actual),expected_count=len(expected),
                missing=sorted(expected-actual),extra=sorted(actual-expected))

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("roster");p.add_argument("glb");p.add_argument("--roster-sha256",required=True)
    a=p.parse_args()
    try:
        with Path(a.roster).open("rb") as f:r=f.read(1024*1024+1)
        if len(r)>1024*1024 or hashlib.sha256(r).hexdigest()!=a.roster_sha256:raise ValueError("pin")
        expected=json.loads(r)
        if type(expected) is not list or any(type(n) is not str or not n for n in expected) or len(expected)!=len(set(expected)):
            raise ValueError("unique roster")
        with Path(a.glb).open("rb") as f:raw=f.read(MAX+1)
        result=review(raw,set(expected))
    except (OSError,ValueError,TypeError,KeyError,AttributeError,struct.error,RecursionError):
        print(json.dumps({"accepted":False,"error":"invalid or unavailable evidence"}));return 2
    print(json.dumps(result,sort_keys=True));return int(not result["accepted"])

if __name__=="__main__":raise SystemExit(main())
