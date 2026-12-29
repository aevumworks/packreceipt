"""Read-only POSIX link or explicit npm cmd-shim 8.0.0 template acceptance."""
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
from .npm_export_review import parse,relative

MAX_JSON=1024*1024
MAX_FILE=32*1024*1024
NAME=re.compile(r"(?:@[a-z0-9_.-]+/)?[a-z0-9][a-z0-9_.-]{0,213}")
BIN=re.compile(r"[A-Za-z0-9_.-]{1,128}")
# SHA-256 of an actual cmd-shim 8.0.0 generated node.cmd after replacing
# only its single script target with a constant placeholder.
CMD_TEMPLATE="f4a318ac7b3e904f97dfcfa8b71e4a5c264c7c8cd5d4f5e8101d2bec17e59220"
CMD_TARGET=re.compile(rb'"%dp0%\\\.\.\\([A-Za-z0-9_.@-]+(?:\\[A-Za-z0-9_.@-]+)+)"')

def cmd_target(data):
    candidates=list(CMD_TARGET.finditer(data))
    if len(candidates)!=1:raise ValueError("unsupported or ambiguous cmd-shim target")
    m=candidates[0]
    if hashlib.sha256(data[:m.start()]+b'"<TARGET>"'+data[m.end():]).hexdigest()!=CMD_TEMPLATE:
        raise ValueError("unknown cmd-shim template")
    parts=m.group(1).decode("ascii").split("\\")
    if any(p in (".","..") for p in parts):raise ValueError("unsupported cmd-shim path")
    return "/".join(parts)

def ordinary(path, directory=False):
    info=path.lstat()
    if (not (stat.S_ISDIR(info.st_mode) if directory else stat.S_ISREG(info.st_mode))
            or getattr(info,"st_file_attributes",0)&getattr(stat,"FILE_ATTRIBUTE_REPARSE_POINT",0)):
        raise ValueError("ordinary local file/directory required")
    return info

def read(path,limit):
    ordinary(path)
    with path.open("rb") as f:
        a=os.fstat(f.fileno())
        if not stat.S_ISREG(a.st_mode) or a.st_size>limit:raise ValueError("byte budget")
        data=f.read(limit+1);b=os.fstat(f.fileno())
    if len(data)!=a.st_size or len(data)>limit or (a.st_size,a.st_mtime_ns,a.st_ctime_ns)!=(b.st_size,b.st_mtime_ns,b.st_ctime_ns):
        raise ValueError("unstable file")
    return data

def nested(root,parts,directory=False):
    for i,part in enumerate(parts):
        root=root/part
        ordinary(root,directory or i<len(parts)-1)
    return root

def inspect(root,contract,*,windows_cmd=False):
    if not windows_cmd and os.name!="posix":raise ValueError("POSIX npm symlink layout required")
    if not isinstance(contract,dict) or set(contract)!={"package","bin","path","sha256"}:
        raise ValueError("approved contract shape")
    name,bin_name,target,pin=(contract[k] for k in ("package","bin","path","sha256"))
    if not isinstance(name,str) or not NAME.fullmatch(name) or not isinstance(bin_name,str) or not BIN.fullmatch(bin_name) or bin_name in (".",".."):
        raise ValueError("invalid package/bin")
    target=relative(target)
    if not isinstance(pin,str) or not re.fullmatch("[0-9a-f]{64}",pin):raise ValueError("invalid target hash")
    ordinary(root,True);root=root.resolve()
    manifest=parse(read(root/"package.json",MAX_JSON))
    direct=any(isinstance(manifest.get(k),dict) and name in manifest[k] for k in ("dependencies","devDependencies","optionalDependencies"))
    modules=nested(root,["node_modules"],True)
    package=nested(modules,name.split("/"),True)
    declared=parse(read(package/"package.json",MAX_JSON)).get("bin")
    # Explicit map subset; alias installation paths are distinct from manifest name.
    if not isinstance(declared,dict):raise ValueError("explicit bin map required")
    selected=declared.get(bin_name)
    if isinstance(selected,str) and selected.startswith("./"):selected=selected[2:]
    manifest_matches=selected==target
    expected=package.joinpath(*target.split("/"))
    try:actual_file=nested(package,target.split("/"));data=read(actual_file,MAX_FILE);sha_matches=hashlib.sha256(data).hexdigest()==pin
    except FileNotFoundError:sha_matches=False
    bindir=nested(modules,[".bin"],True)
    if windows_cmd:
        link=bindir/(bin_name+".cmd")
        try:actual=cmd_target(read(link,64*1024))
        except FileNotFoundError:link_matches=False
        else:link_matches=actual==name+"/"+target
    else:
        link=bindir/bin_name
        try:info=link.lstat()
        except FileNotFoundError:link_matches=False
        else:
            if not stat.S_ISLNK(info.st_mode):raise ValueError("unsupported non-symlink bin")
            literal=os.readlink(link)
            if os.path.isabs(literal):raise ValueError("expected relative npm symlink")
            link_matches=literal==os.path.relpath(expected,bindir)
    return {"matched":direct and manifest_matches and sha_matches and link_matches,
            "direct_dependency":direct,"manifest_bin_matches":manifest_matches,
            "approved_file_sha256_matches":sha_matches,"selected_link_matches":link_matches}

def run(root,contract,pin,windows_cmd=False):
    try:
        raw=read(contract,128*1024)
        if not isinstance(pin,str) or hashlib.sha256(raw).hexdigest()!=pin:raise ValueError("contract pin")
        result=inspect(root,parse(raw),windows_cmd=windows_cmd);result["contract_sha256"]=pin
    except (OSError,ValueError,TypeError,KeyError,AttributeError,RuntimeError,RecursionError):
        print("npm bin link evidence unavailable",file=sys.stderr);return 2
    print(json.dumps(result,sort_keys=True));return int(not result["matched"])
