"""Find potential top-level npm bin collisions from a pinned v3 lockfile."""
import hashlib
import json
import re
import sys
from .npm_bin_review import NAME,BIN,read
from .npm_export_review import parse,relative

MAX_LOCK=8*1024*1024
ROOT_KINDS=("dependencies","devDependencies","optionalDependencies","peerDependencies")

def inspect(raw):
    if type(raw) is not bytes or len(raw)>MAX_LOCK:raise ValueError("lock byte budget")
    doc=parse(raw)
    if not isinstance(doc,dict) or doc.get("lockfileVersion")!=3 or type(doc.get("lockfileVersion")) is not int:
        raise ValueError("npm lockfile v3 required")
    packages=doc.get("packages")
    if not isinstance(packages,dict) or not 1<=len(packages)<=20000 or not isinstance(packages.get(""),dict):
        raise ValueError("bounded package roster required")
    root=packages[""];declared={}
    if root.get("workspaces"):raise ValueError("workspace links outside scope")
    for kind in ROOT_KINDS:
        values=root.get(kind,{})
        if not isinstance(values,dict):raise ValueError("invalid root dependency declaration")
        for name in values:
            if not NAME.fullmatch(name):raise ValueError("unsupported dependency key")
            declared.setdefault(name,[]).append(kind)
    groups={};nested=0;top=0;count=0
    seen=set()
    for slot,entry in packages.items():
        if slot=="":continue
        if not isinstance(entry,dict) or not slot.startswith("node_modules/"):
            raise ValueError("unsupported lock layout")
        key=slot[len("node_modules/"):]
        if "/node_modules/" in key:
            if not all(NAME.fullmatch(part) for part in key.split("/node_modules/")):raise ValueError("unsupported nested slot")
            nested+=1;continue
        if not NAME.fullmatch(key) or entry.get("link") or key.casefold() in seen:
            raise ValueError("linked, aliased case or unsupported root slot")
        seen.add(key.casefold());top+=1
        bins=entry.get("bin",{})
        if not isinstance(bins,dict):raise ValueError("explicit bin map required")
        for bin_name,target in bins.items():
            if not BIN.fullmatch(bin_name) or bin_name in (".","..") or not isinstance(target,str):
                raise ValueError("unsupported bin declaration")
            if target.startswith("./"):target=target[2:]
            relative(target)
            count+=1
            if count>100000:raise ValueError("bin declaration budget")
            groups.setdefault(bin_name.casefold(),[]).append({"bin":bin_name,"slot":key,
                "target":target,"root_dependency_kinds":declared.get(key,[])})
    collisions=[]
    for key,items in sorted(groups.items()):
        if len(items)>1:
            collisions.append({"folded_bin":key,"exact_name_collision":len({r["bin"] for r in items})<len(items),
                               "candidates":sorted(items,key=lambda x:(x["slot"],x["bin"]))})
    return {"scope":"declared_root_bin_collision_risk","top_level_slots":top,"nested_slots_ignored":nested,
            "declared_bin_entries":count,"collisions":collisions,"collision_count":len(collisions),
            "winner_predicted":False,"installation_verified":False}

def run(lock,pin):
    try:
        raw=read(lock,MAX_LOCK)
        if not isinstance(pin,str) or hashlib.sha256(raw).hexdigest()!=pin:raise ValueError("lock pin")
        result=inspect(raw);result["lock_sha256"]=pin
    except (OSError,ValueError,TypeError,KeyError,RuntimeError,RecursionError):
        print("npm bin lock evidence unavailable",file=sys.stderr);return 2
    print(json.dumps(result,sort_keys=True));return int(bool(result["collision_count"]))
