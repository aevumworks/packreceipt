"""Read-only top-level source-module resolution under explicit ordinary roots."""
import hashlib
import io
import zipfile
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
    if not isinstance(c,dict) or set(c) not in ({"module","root_index","path","sha256"},{"module","root_index","path","sha256","approved_wheel_sha256"}) or type(c["root_index"]) is not int or not 0<=c["root_index"]<len(roots) or not isinstance(c["sha256"],str) or not re.fullmatch("[0-9a-f]{64}",c["sha256"]):raise ValueError("invalid contract")
    if "approved_wheel_sha256" in c and (not isinstance(c["approved_wheel_sha256"],str) or not re.fullmatch("[0-9a-f]{64}",c["approved_wheel_sha256"])):raise ValueError("invalid approved wheel pin")
    validate_path(c["path"])
    if c["path"] not in (c["module"]+".py",c["module"]+"/__init__.py"):raise ValueError("unsupported contract path")
    observed=resolve(c["module"],roots)
    expected={k:c[k] for k in ("root_index","path","sha256")}
    return {"scope":"explicit_top_level_source_binding","contract_sha256":pin,"module":c["module"],"matched":observed==expected,"expected":expected,"observed":observed,**({"approved_wheel_sha256":c["approved_wheel_sha256"]} if "approved_wheel_sha256" in c else {})}


def compile_contract(wheel,pin,module,root_index,out):
    """Compile selected direct purelib source member; do not install/import."""
    from .wheel_record import review as review_record,MAX_BYTES as WHEEL_BYTES
    from .wheel_tag_review import review_declarations
    if not isinstance(module,str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,127}",module):raise ValueError("top-level module only")
    if type(root_index) is not int or not 0<=root_index<64:raise ValueError("invalid root index")
    if not isinstance(pin,str) or not re.fullmatch("[0-9a-f]{64}",pin):raise ValueError("approved wheel pin required")
    wheel=Path(wheel);raw=file_bytes(wheel,WHEEL_BYTES)
    if hashlib.sha256(raw).hexdigest()!=pin:raise ValueError("approved wheel pin mismatch")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        record=review_record(archive)
        tags=review_declarations(archive,wheel.name,record)
        if not record["matched"] or not tags["matched"] or not tags["root_is_purelib"] or any(not t.startswith("py") or not t.endswith("-none-any") for t in tags["filename_tags"]):raise ValueError("unsupported wheel RECORD or purelib tags")
        names=archive.namelist()
        # This deliberately excludes remapped library members, where the
        # destination's identity needs a separate wheel spread contract.
        if any(re.search(r"^[^/]+\.data/(purelib|platlib)/",n) for n in names):raise ValueError("remapped library members unsupported")
        matches=[n for n in (module+".py",module+"/__init__.py") if n in names]
        if len(matches)!=1:raise ValueError("missing or ambiguous direct source member")
        member=matches[0]
        if archive.getinfo(member).file_size>MAX_BYTES:raise ValueError("source bytes budget")
        data=archive.read(member)
    contract={"module":module,"root_index":root_index,"path":member,"sha256":hashlib.sha256(data).hexdigest(),"approved_wheel_sha256":pin}
    payload=(json.dumps(contract,sort_keys=True,indent=2)+"\n").encode("ascii")
    out=Path(out);checked(out.parent,"dir")
    with out.open("xb") as stream:stream.write(payload)
    return {"scope":"import_contract_from_pinned_direct_purelib_member","approved_wheel_sha256":pin,"contract_sha256":hashlib.sha256(payload).hexdigest(),"member":member,"root_index":root_index}
