"""Pin source files separately from unconditional local-directory pylock entries."""
import hashlib
import json
import os
from pathlib import Path, PureWindowsPath
import stat

from .core import SCHEMA, is_link, scan, validate_manifest, validate_path, unique_json_object
from .pip_plan_review import canonical, HEX

MAX_LOCK=1024*1024
MAX_CONTRACT=4*1024*1024
MAX_FILES=4096
MAX_BYTES=256*1024*1024
MAX_PACKAGES=64
CONTRACT_SCHEMA="packreceipt.local-pylock-source.v1"


def read(path,limit):
    with Path(path).open("rb") as f:data=f.read(limit+1)
    if not data or len(data)>limit:raise ValueError("bounded local file required")
    return data


def sha(data):return hashlib.sha256(data).hexdigest()


def ordinary(path, directory):
    path=Path(path).absolute()
    for item in [path,*path.parents]:
        info=item.lstat()
        if is_link(info):raise ValueError("linked path refused")
        if item==path and not (stat.S_ISDIR(info.st_mode) if directory else stat.S_ISREG(info.st_mode)):
            raise ValueError("ordinary local path required")
    return path.resolve(strict=True)


def local_root(root,lock_path):
    root=ordinary(root,True)
    lock=ordinary(lock_path,False)
    if not lock.is_relative_to(root):raise ValueError("lock outside approved workspace")
    return root,lock


def resolve_directory(root,base,path):
    if (not isinstance(path,str) or not path or len(path)>1024 or "\\" in path or "\x00" in path
            or path.startswith("/") or PureWindowsPath(path).drive or ":" in path):
        raise ValueError("relative POSIX directory path required")
    current=base
    for part in path.split("/"):
        if part==".":continue
        if not part:raise ValueError("empty path component")
        if part=="..":
            if current==root:raise ValueError("directory escapes approved workspace")
            current=current.parent
        else:
            current=current/part
            info=current.lstat()
            if is_link(info) or not stat.S_ISDIR(info.st_mode):
                raise ValueError("non-directory or link in source path")
    if not current.is_relative_to(root):raise ValueError("directory escapes approved workspace")
    return ordinary(current,True)


def roster(root,lock,data):
    # PackReceipt remains usable on Python 3.10; this command requires the
    # standard-library TOML parser introduced in Python 3.11.
    import tomllib
    value=tomllib.loads(data.decode("utf8"))
    if (type(value) is not dict or set(value)!={"lock-version","created-by","packages"}
            or value["lock-version"]!="1.0" or type(value["created-by"]) is not str
            or type(value["packages"]) is not list or not 1<=len(value["packages"])<=MAX_PACKAGES):
        raise ValueError("only unconditional local-directory pylock v1 subset supported")
    out={};paths=[]
    for package in value["packages"]:
        if type(package) is not dict or set(package)!={"name","directory"}:
            raise ValueError("mixed, conditional or version-specific lock unsupported")
        name=canonical(package["name"])
        if name in out:raise ValueError("duplicate normalized name")
        entry=package["directory"]
        if type(entry) is not dict or set(entry) not in ({"path"},{"path","editable"}):
            raise ValueError("ordinary directory entry required")
        if "editable" in entry and type(entry["editable"]) is not bool:
            raise ValueError("invalid editable flag")
        directory=resolve_directory(root,lock.parent,entry["path"])
        if any(directory.is_relative_to(p) or p.is_relative_to(directory) for p in paths):
            raise ValueError("overlapping local source trees")
        paths.append(directory)
        out[name]={"path":directory.relative_to(root).as_posix(),"editable":entry.get("editable",False)}
    return out


def preflight(folder):
    stack=[folder];count=0;total=0
    while stack:
        directory=stack.pop()
        with os.scandir(directory) as entries:
            for item in entries:
                count+=1
                if count>MAX_FILES:raise ValueError("source entry budget")
                path=Path(item.path);info=path.lstat()
                if is_link(info):raise ValueError("linked source file refused")
                if stat.S_ISDIR(info.st_mode):stack.append(path)
                elif stat.S_ISREG(info.st_mode):
                    total+=info.st_size
                    if total>MAX_BYTES:raise ValueError("source byte budget")
                else:raise ValueError("special source entry refused")
    return True


def snapshot(folder):
    preflight(folder)
    files=scan(folder,label="local-source")["files"]
    if not files or len(files)>MAX_FILES or sum(f["size"] for f in files)>MAX_BYTES:
        raise ValueError("source snapshot budget")
    return {f["path"]:{"size":f["size"],"sha256":f["sha256"]} for f in files}


def capture(root,lock_path,out,pin):
    root,lock=local_root(root,lock_path)
    data=read(lock,MAX_LOCK)
    if sha(data)!=pin:raise ValueError("approved lock pin mismatch")
    packages=roster(root,lock,data)
    out=Path(out).absolute()
    for name,row in packages.items():
        folder=root/row["path"]
        if out.resolve().is_relative_to(folder):raise ValueError("write contract outside approved source trees")
        row["files"]=snapshot(folder)
    if read(lock,MAX_LOCK)!=data:raise ValueError("lock changed during capture")
    contract={"schema":CONTRACT_SCHEMA,"lock_sha256":pin,
              "lock_path":lock.relative_to(root).as_posix(),"packages":packages}
    blob=(json.dumps(contract,sort_keys=True,separators=(",",":"))+"\n").encode("utf8")
    validate(contract)
    if len(blob)>MAX_CONTRACT:raise ValueError("contract budget")
    with out.open("xb") as f:f.write(blob)
    return {"contract_sha256":sha(blob),"packages":len(packages),"lock_sha256":pin}


def validate(contract):
    if (type(contract) is not dict or set(contract)!={"schema","lock_sha256","lock_path","packages"}
            or contract["schema"]!=CONTRACT_SCHEMA or not isinstance(contract["lock_sha256"],str)
            or not HEX.fullmatch(contract["lock_sha256"])):
        raise ValueError("invalid local source contract")
    validate_path(contract["lock_path"])
    packages=contract["packages"]
    if type(packages) is not dict or not 1<=len(packages)<=MAX_PACKAGES:raise ValueError("package budget")
    for name,row in packages.items():
        if canonical(name)!=name or type(row) is not dict or set(row)!={"path","editable","files"}:
            raise ValueError("invalid package contract")
        if row["path"]!=".":validate_path(row["path"])
        if type(row["editable"]) is not bool:raise ValueError("invalid editable flag")
        files=row["files"]
        if type(files) is not dict or not 1<=len(files)<=MAX_FILES:raise ValueError("file budget")
        if any(type(v) is not dict or set(v)!={"size","sha256"} for v in files.values()):
            raise ValueError("invalid file declaration")
        validate_manifest({"schema":SCHEMA,"algorithm":"sha256","label":"local",
                           "files":[{"path":k,**v} for k,v in files.items()]})
        if sum(v["size"] for v in files.values())>MAX_BYTES:raise ValueError("source byte budget")
    return packages


def review(root,lock_path,contract_path,pin):
    raw=read(contract_path,MAX_CONTRACT)
    if sha(raw)!=pin:raise ValueError("contract pin mismatch")
    contract=json.loads(raw.decode("utf8"),object_pairs_hook=unique_json_object)
    approved=validate(contract)
    root,lock=local_root(root,lock_path)
    data=read(lock,MAX_LOCK)
    if lock.relative_to(root).as_posix()!=contract["lock_path"] or sha(data)!=contract["lock_sha256"]:
        raise ValueError("lock bytes or location changed")
    actual=roster(root,lock,data)
    if actual!={name:{"path":row["path"],"editable":row["editable"]} for name,row in approved.items()}:
        raise ValueError("package roster or locations changed")
    reports={}
    for name,row in approved.items():
        observed=snapshot(root/row["path"])
        wanted=row["files"]
        added=sorted(observed.keys()-wanted.keys())
        removed=sorted(wanted.keys()-observed.keys())
        changed=sorted(k for k in wanted.keys()&observed.keys() if wanted[k]!=observed[k])
        reports[name]={"matched":not (added or removed or changed),"added":added,
                       "removed":removed,"changed":changed}
    if read(lock,MAX_LOCK)!=data:raise ValueError("lock changed during review")
    return {"matched":all(x["matched"] for x in reports.values()),"packages":reports,
            "contract_sha256":pin,"lock_sha256":contract["lock_sha256"]}
