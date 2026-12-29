"""Review explicit launcher declarations in one independently pinned wheel."""
import argparse
import configparser
import csv
import zlib
import hashlib
import io
import json
from pathlib import Path
import re
import zipfile

from .wheel_record import review as record_review, MAX_BYTES
from .wheel_entrypoint_review import parse, validate, NAME, IDENTIFIER

def review_archive(archive,kind,name):
    record=record_review(archive)
    if not record["matched"]:
        return {"matched":False,"record_matches":False,"launcher_status":"unavailable","evidence":[]}
    names=[n for n in archive.namelist() if not n.endswith("/")]
    rec,=[n for n in names if n.endswith(".dist-info/RECORD")]
    info=rec.rsplit("/",1)[0]
    if "/" in info:raise ValueError("root dist-info required")
    prefix=info[:-len(".dist-info")]+".data/"
    metadata=[n for n in names if n.endswith(".dist-info/entry_points.txt")]
    if metadata and metadata!=[info+"/entry_points.txt"]:raise ValueError("ambiguous entry-point metadata")
    for n in names:
        parts=n.split("/")
        if len(parts)>2 and parts[0].endswith(".data") and parts[1] in ("purelib","platlib","scripts") and not n.startswith(prefix):
            raise ValueError("foreign wheel spread")
    evidence=[]
    if kind=="console":
        if not isinstance(name,str) or not NAME.fullmatch(name):raise ValueError("explicit command name required")
        entries={}
        if metadata:
            if archive.getinfo(metadata[0]).file_size>128*1024:raise ValueError("entry-point budget")
            raw=archive.read(metadata[0])
            entries=parse(raw)
            # A same-name GUI script is not console evidence, but can collide.
            cfg=configparser.ConfigParser(interpolation=None,strict=True,delimiters=("=",),empty_lines_in_values=False)
            cfg.optionxform=str;cfg.read_string(raw.decode("utf8"))
            for n,target in validate(dict(cfg["gui_scripts"]) if cfg.has_section("gui_scripts") else {}).items():
                if n.casefold()==name.casefold():evidence.append({"name":n,"kind":"gui_scripts","target":target})
        for n,target in entries.items():
            if n.casefold()==name.casefold():evidence.append({"name":n,"kind":"console_scripts","target":target})
        for n in names:
            parts=n.split("/")
            if len(parts)>2 and parts[0].endswith(".data") and parts[1]=="scripts":
                if not n.startswith(prefix+"scripts/") or len(parts)!=3:raise ValueError("unsupported script spread")
                if parts[2].casefold()==name.casefold():evidence.append({"name":parts[2],"kind":"wheel_data_script","member":n})
        exact=[v for v in evidence if v["name"]==name and v["kind"]!="gui_scripts"]
        status="declared" if len(evidence)==1 and len(exact)==1 else "not_declared" if not evidence else "ambiguous_or_case_different"
    elif kind=="python-module":
        if not isinstance(name,str) or not re.fullmatch(IDENTIFIER,name) or len(name)>256:raise ValueError("explicit module name required")
        path=name.replace(".","/")
        members=[path+".py",path+"/__main__.py"]
        for n in names:
            relative=n
            if n.startswith(prefix+"purelib/"):relative=n[len(prefix+"purelib/"):]
            elif n.startswith(prefix+"platlib/"):relative=n[len(prefix+"platlib/"):]
            if relative in members:
                evidence.append({"kind":"python_module_candidate","member":n})
        # The declared module/package may still fail to import or run.
        status="declared" if len(evidence)==1 else "not_declared" if not evidence else "ambiguous_or_case_different"
    else:raise ValueError("unsupported launcher kind")
    return {"matched":status=="declared","record_matches":True,"launcher_status":status,"evidence":evidence,
            "scope":"one wheel declaration only; no installation, PATH, import, callable, or subcommand validation"}

def review(path,kind,name,pin):
    if not isinstance(pin,str) or not re.fullmatch("[a-f0-9]{64}",pin):raise ValueError("approved wheel digest required")
    path=Path(path)
    if not path.is_file():raise ValueError("local regular wheel required")
    with path.open("rb") as f:raw=f.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES or hashlib.sha256(raw).hexdigest()!=pin:raise ValueError("wheel budget or pin mismatch")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:r=review_archive(z,kind,name)
    return {**r,"wheel_sha256":pin,"launcher_kind":kind,"launcher_name":name}

def add_arguments(p):
    p.add_argument("wheel",type=Path)
    p.add_argument("--kind",required=True,choices=["console","python-module"])
    p.add_argument("--name",required=True)
    p.add_argument("--require-wheel-sha256",required=True)

def run_args(a):
    try:r=review(a.wheel,a.kind,a.name,a.require_wheel_sha256)
    except (OSError,ValueError,RuntimeError,TypeError,zipfile.BadZipFile,NotImplementedError,configparser.Error,csv.Error,zlib.error,EOFError):
        import sys
        print("wheel launcher evidence unavailable",file=sys.stderr)
        return 2
    print(json.dumps(r,sort_keys=True));return int(not r["matched"])

def main():
    p=argparse.ArgumentParser(description=__doc__)
    add_arguments(p)
    return run_args(p.parse_args())
if __name__=="__main__":raise SystemExit(main())
