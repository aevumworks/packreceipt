"""Compare one approved entry-point group across an exact pinned wheel set."""
import argparse
import configparser
import csv
import hashlib
import io
import json
from pathlib import Path
import re
import sys
import zipfile
import zlib

from .wheel_record import review as record_review, MAX_BYTES, MAX_FILES
from .wheel_entrypoint_review import NAME, IDENTIFIER, unique

# Plugin groups can name a module object itself, unlike script launchers.
TARGET=re.compile(IDENTIFIER+r"(?::"+IDENTIFIER+r")?\Z")

HEX=re.compile(r"[a-f0-9]{64}\Z")
WHEEL=re.compile(r"[A-Za-z0-9][A-Za-z0-9_.+-]{0,255}\.whl\Z")


def checked(value):
    if not isinstance(value,dict) or set(value)!={"group","wheels","entries"}:
        raise ValueError("explicit group, wheels and entries required")
    group,wheels,entries=value["group"],value["wheels"],value["entries"]
    if (not isinstance(group,str) or len(group)>128 or not re.fullmatch(IDENTIFIER,group)
            or group in {"console_scripts","gui_scripts"}
            or not isinstance(wheels,dict) or not 1<=len(wheels)<=64
            or any(not WHEEL.fullmatch(n) or not isinstance(h,str) or not HEX.fullmatch(h)
                   for n,h in wheels.items())
            or len({n.casefold() for n in wheels})!=len(wheels)
            or not isinstance(entries,dict) or len(entries)>4096):
        raise ValueError("bounded plugin contract required")
    for name,item in entries.items():
        if (not NAME.fullmatch(name) or not isinstance(item,dict) or set(item)!={"wheel","target"}
                or not isinstance(item["wheel"],str) or item["wheel"] not in wheels
                or not isinstance(item["target"],str) or len(item["target"])>512
                or not TARGET.fullmatch(item["target"])):
            raise ValueError("invalid approved plugin declaration")
    return value


def decode(raw,pin):
    if len(raw)>128*1024 or hashlib.sha256(raw).hexdigest()!=pin:
        raise ValueError("contract byte pin mismatch")
    return checked(json.loads(raw.decode("utf8"),object_pairs_hook=unique))


def group_entries(archive,group):
    names=archive.namelist()
    record,=[n for n in names if n.endswith(".dist-info/RECORD")]
    info=record.rsplit("/",1)[0]
    if "/" in info:raise ValueError("non-root dist-info")
    metadata=[n for n in names if n.endswith(".dist-info/entry_points.txt")]
    if not metadata:return {}
    if metadata!=[info+"/entry_points.txt"] or archive.getinfo(metadata[0]).file_size>128*1024:
        raise ValueError("ambiguous or oversized entry points")
    cfg=configparser.ConfigParser(interpolation=None,strict=True,delimiters=("=",),
                                  empty_lines_in_values=False)
    cfg.optionxform=str
    text=archive.read(metadata[0]).decode("utf8")
    try:cfg.read_string(text)
    except configparser.Error as error:raise ValueError("invalid entry-point metadata") from error
    if cfg.defaults() or "[DEFAULT]" in text:
        raise ValueError("unsupported default entry-point inheritance")
    result=dict(cfg[group]) if cfg.has_section(group) else {}
    if any(not NAME.fullmatch(name) or len(target)>512 or not TARGET.fullmatch(target)
           for name,target in result.items()):
        raise ValueError("unsupported selected plugin declaration")
    return result


def review(paths,contract_raw,pin):
    contract=decode(contract_raw,pin)
    paths=[Path(p) for p in paths]
    if len(paths)!=len(contract["wheels"]) or {p.name for p in paths}!=set(contract["wheels"]):
        raise ValueError("explicit wheel roster differs")
    total=expanded=members=plugin_count=0
    actual={}
    for path in sorted(paths,key=lambda p:p.name):
        if not path.is_file():raise ValueError("local wheel required")
        with path.open("rb") as stream:raw=stream.read(MAX_BYTES-total+1)
        total+=len(raw)
        if total>MAX_BYTES or hashlib.sha256(raw).hexdigest()!=contract["wheels"][path.name]:
            raise ValueError("wheel pin or byte budget mismatch")
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            expanded+=sum(i.file_size for i in archive.infolist())
            members+=len(archive.infolist())
            if expanded>MAX_BYTES or members>MAX_FILES:
                raise ValueError("combined expansion budget")
            if not record_review(archive)["matched"]:
                return {"matched":False,"record_matches":False,"entries":None,"contract_sha256":pin}
            for name,target in group_entries(archive,contract["group"]).items():
                actual.setdefault(name,[]).append({"wheel":path.name,"target":target})
                plugin_count+=1
                if plugin_count>4096:raise ValueError("plugin roster budget")
    entries={}
    for name in sorted(set(actual)|set(contract["entries"])):
        observed=actual.get(name,[])
        expected=contract["entries"].get(name)
        status=("ambiguous" if len(observed)>1 else "missing" if not observed else
                "unexpected" if expected is None else "matched" if observed[0]==expected else "binding_changed")
        entries[name]={"status":status,"observed":observed}
    return {"matched":all(row["status"]=="matched" for row in entries.values()),"record_matches":True,
            "contract_sha256":pin,"group":contract["group"],"entries":entries,
            "scope":"exact selected wheel declarations; no installation or plugin execution"}


def add_arguments(parser):
    parser.add_argument("contract",type=Path)
    parser.add_argument("wheels",type=Path,nargs="+")
    parser.add_argument("--require-contract-sha256",required=True)


def run_args(args):
    try:
        with args.contract.open("rb") as stream:raw=stream.read(128*1024+1)
        result=review(args.wheels,raw,args.require_contract_sha256)
    except (OSError,ValueError,RuntimeError,TypeError,zipfile.BadZipFile,NotImplementedError,configparser.Error,csv.Error,zlib.error,EOFError,RecursionError):
        print("wheel plugin-roster evidence unavailable",file=sys.stderr)
        return 2
    print(json.dumps(result,sort_keys=True))
    return int(not result["matched"])


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__);add_arguments(parser)
    raise SystemExit(run_args(parser.parse_args()))
