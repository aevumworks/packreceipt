"""Read-only top-level source-module resolution under explicit ordinary roots."""
import hashlib
import importlib.machinery as mach
import json
import os
from pathlib import Path
import re
import stat

from .core import is_link, unique_json_object, validate_path

MAX_BYTES=4*1024*1024

def checked(path,kind=None):
    path=Path(os.path.abspath(path))
    for p in (*reversed(path.parents),path):
        info=p.lstat()
        if is_link(info):raise ValueError("linked path")
    info=path.lstat()
    if kind=="dir" and not stat.S_ISDIR(info.st_mode):raise ValueError("ordinary directory required")
    if kind=="file" and not stat.S_ISREG(info.st_mode):raise ValueError("ordinary file required")
    return path

def file_bytes(path,limit):
    p=checked(path,"file")
    if p.stat().st_size>limit:raise ValueError("file budget")
    with p.open("rb") as f:raw=f.read(limit+1)
    if len(raw)>limit:raise ValueError("file budget")
    return raw

LOADERS=((mach.ExtensionFileLoader,mach.EXTENSION_SUFFIXES),
         (mach.SourceFileLoader,mach.SOURCE_SUFFIXES),
         (mach.SourcelessFileLoader,mach.BYTECODE_SUFFIXES))

def resolve(name,roots):
    if not isinstance(name,str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,127}",name):raise ValueError("top-level module only")
    if not 1<=len(roots)<=64:raise ValueError("root budget")
    roots=[checked(p,"dir") for p in roots]
    if len(set(roots))!=len(roots):raise ValueError("duplicate root")
    for index,root in enumerate(roots):
        folder=root/name
        if folder.is_symlink() or folder.exists():checked(folder)
        finder=mach.FileFinder(str(root),*LOADERS) # private built-in finder, no global path hooks
        spec=finder.find_spec(name)
        if spec is None or spec.loader is None:continue # namespace portion, later regular module wins
        if type(spec.loader) is not mach.SourceFileLoader or spec.origin is None:raise ValueError("unsupported non-source binding")
        origin=checked(Path(spec.origin),"file")
        rel=origin.relative_to(root).as_posix()
        return {"root_index":index,"path":rel,"sha256":hashlib.sha256(file_bytes(origin,MAX_BYTES)).hexdigest()}
    return None

def review(contract,pin,roots):
    raw=file_bytes(contract,128*1024)
    if not isinstance(pin,str) or not re.fullmatch("[0-9a-f]{64}",pin) or hashlib.sha256(raw).hexdigest()!=pin:raise ValueError("contract hash mismatch")
    c=json.loads(raw,object_pairs_hook=unique_json_object)
    if not isinstance(c,dict) or set(c)!={"module","root_index","path","sha256"} or type(c["root_index"]) is not int or not 0<=c["root_index"]<len(roots) or not isinstance(c["sha256"],str) or not re.fullmatch("[0-9a-f]{64}",c["sha256"]):raise ValueError("invalid contract")
    validate_path(c["path"])
    if c["path"] not in (c["module"]+".py",c["module"]+"/__init__.py"):raise ValueError("unsupported contract path")
    observed=resolve(c["module"],roots)
    expected={k:c[k] for k in ("root_index","path","sha256")}
    return {"scope":"explicit_top_level_source_binding","contract_sha256":pin,"module":c["module"],"matched":observed==expected,"expected":expected,"observed":observed}
