"""Compare wheel filename compatibility tags and internal WHEEL tags."""
import argparse
import io
from itertools import product
import json
from pathlib import Path
import re
import zipfile

from .wheel_record import review as record_review, MAX_BYTES


COMPONENT=re.compile(r"[a-z0-9_]{1,64}\Z")


def expand(value):
    parts=value.split("-")
    if len(parts)!=3 or len(value)>512:
        raise ValueError("ordinary compatibility tag required")
    axes=[axis.split(".") for axis in parts]
    if any(len(set(axis))!=len(axis) or not all(COMPONENT.fullmatch(x) for x in axis) for axis in axes):
        raise ValueError("invalid compatibility tag")
    if len(axes[0])*len(axes[1])*len(axes[2])>512:
        raise ValueError("expanded tag budget")
    return {"-".join(combo) for combo in product(*axes)}


def filename_tags(name):
    if not name.endswith(".whl") or len(name)>512:raise ValueError("wheel filename required")
    parts=name[:-4].rsplit("-",3)
    if len(parts)!=4 or "-" not in parts[0]:raise ValueError("unsupported wheel filename")
    return expand("-".join(parts[1:]))


def metadata_tags(raw):
    if len(raw)>128*1024:raise ValueError("WHEEL metadata budget")
    tags=set();pure=[]
    for line in raw.decode("ascii").splitlines():
        if not line:break
        if line[0].isspace() or ":" not in line:raise ValueError("unsupported folded/malformed header")
        key,value=line.split(":",1)
        if key.lower()=="tag":
            expanded=expand(value.strip())
            if tags&expanded:raise ValueError("duplicate WHEEL tag")
            tags.update(expanded)
            if len(tags)>512:raise ValueError("expanded tag budget")
        elif key.lower()=="root-is-purelib":
            pure.append(value.strip())
    if not tags or len(pure)!=1 or pure[0] not in ("true","false"):
        raise ValueError("expected WHEEL tags and one Root-Is-Purelib declaration")
    return tags,pure[0]=="true"


def review_archive(archive,name,require_universal=False):
    return review_declarations(archive,name,record_review(archive),require_universal)


def review_declarations(archive,name,record,require_universal=False):
    # Only called after the same open archive has been checked against RECORD.
    if not record["matched"]:
        return {"scope":"wheel_declared_compatibility","matched":False,"record_matches":False}
    names=archive.namelist()
    receipt,=[n for n in names if n.endswith(".dist-info/RECORD")]
    member=receipt.rsplit("/",1)[0]+"/WHEEL"
    if [n for n in names if n.endswith(".dist-info/WHEEL")]!=[member]:
        raise ValueError("ambiguous WHEEL metadata")
    if archive.getinfo(member).file_size>128*1024:
        raise ValueError("WHEEL metadata budget")
    filename=filename_tags(name)
    metadata,pure=metadata_tags(archive.read(member))
    same=filename==metadata
    universal=filename==metadata=={"py3-none-any"} and pure
    return {"scope":"wheel_declared_compatibility","matched":same and (universal or not require_universal),
            "record_matches":True,"tag_sets_match":same,"filename_tags":sorted(filename),
            "metadata_tags":sorted(metadata),"root_is_purelib":pure,
            "only_filename":sorted(filename-metadata),"only_metadata":sorted(metadata-filename),
            "require_universal":require_universal,"universal_declared":universal}


def review(path,require_universal=False):
    path=Path(path)
    if not path.is_file():raise ValueError("regular trusted wheel required")
    with path.open("rb") as stream:data=stream.read(MAX_BYTES+1)
    if len(data)>MAX_BYTES:raise ValueError("wheel byte budget")
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        return review_archive(archive,path.name,require_universal)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wheel",type=Path)
    parser.add_argument("--require-universal",action="store_true")
    args=parser.parse_args()
    try:result=review(args.wheel,args.require_universal)
    except Exception:parser.exit(2,"wheel compatibility evidence unavailable\n")
    print(json.dumps(result,sort_keys=True))
    return int(not result["matched"])


if __name__=="__main__":raise SystemExit(main())
