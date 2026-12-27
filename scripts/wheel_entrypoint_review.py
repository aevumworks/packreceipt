"""Compare approved console-script targets with one trusted unsigned wheel's metadata."""
import argparse
import configparser
import io
import json
from pathlib import Path
import re
import zipfile

try:
    from .wheel_record import review as record_review,MAX_BYTES
except ImportError:
    from wheel_record import review as record_review,MAX_BYTES

NAME=re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}\Z")
IDENTIFIER=r"[A-Za-z_][A-Za-z_0-9]*(?:\.[A-Za-z_][A-Za-z_0-9]*)*"
TARGET=re.compile(IDENTIFIER+r":"+IDENTIFIER+r"\Z")


def validate(entries):
    if not isinstance(entries,dict) or len(entries)>128:
        raise ValueError("unsupported entry-point inventory")
    seen=set()
    for name,target in entries.items():
        if (not isinstance(name,str) or not NAME.fullmatch(name) or name.casefold() in seen
                or not isinstance(target,str) or len(target)>512 or not TARGET.fullmatch(target)):
            raise ValueError("unsupported or ambiguous console-script target")
        seen.add(name.casefold())
    return entries


def parse(raw):
    if len(raw)>128*1024:raise ValueError("entry-point metadata budget")
    cfg=configparser.ConfigParser(interpolation=None,strict=True,delimiters=("=",),
                                  empty_lines_in_values=False)
    cfg.optionxform=str
    cfg.read_string(raw.decode("utf-8"))
    if cfg.defaults() or "[DEFAULT]" in raw.decode("utf-8"):
        raise ValueError("unsupported default inheritance")
    return validate(dict(cfg["console_scripts"]) if cfg.has_section("console_scripts") else {})


def review_archive(archive,expected):
    """Inspect the same open archive used for the release's package checks."""
    expected=validate(expected)
    if not expected:raise ValueError("nonempty approved console scripts required")
    record=record_review(archive)
    if not record["matched"]:
        return {"matched":False,"record_matches":False,"entries":None}
    names=archive.namelist()
    record_name,=[n for n in names if n.endswith(".dist-info/RECORD")]
    prefix=record_name.rsplit("/",1)[0]
    if "/" in prefix:raise ValueError("non-root dist-info")
    metadata=[n for n in names if n.endswith(".dist-info/entry_points.txt")]
    if metadata and metadata!=[prefix+"/entry_points.txt"]:
        raise ValueError("ambiguous entry-point metadata")
    actual={}
    if metadata:
        if archive.getinfo(metadata[0]).file_size>128*1024:raise ValueError("metadata budget")
        actual=parse(archive.read(metadata[0]))
    entries={}
    for name in sorted(expected.keys()|actual.keys()):
        entries[name]=("unexpected" if name not in expected else "missing" if name not in actual
                       else "matched" if actual[name]==expected[name] else "target_changed")
    return {"matched":all(v=="matched" for v in entries.values()),"record_matches":True,"entries":entries}


def review(path,expected):
    path=Path(path)
    if not path.is_file():raise ValueError("local wheel required")
    with path.open("rb") as source:raw=source.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES:raise ValueError("wheel byte budget")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        return review_archive(archive,expected)


def unique(pairs):
    d={}
    for k,v in pairs:
        if k in d:raise ValueError("duplicate approved key")
        d[k]=v
    return d


def decode_contract(raw):
    if len(raw)>128*1024:raise ValueError("contract budget")
    return validate(json.loads(raw.decode("utf-8"),object_pairs_hook=unique))

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("wheel",type=Path);p.add_argument("contract",type=Path)
    a=p.parse_args()
    try:
        with a.contract.open("rb") as stream:raw=stream.read(128*1024+1)
        result=review(a.wheel,decode_contract(raw))
    except Exception:
        p.exit(2,"wheel console-script evidence unavailable\n")
    print(json.dumps(result,sort_keys=True))
    return int(not result["matched"])


if __name__=="__main__":raise SystemExit(main())
