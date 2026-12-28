"""Independently validate selected wheels and detect shared library file ownership."""
import csv
import hashlib
import io
from pathlib import Path
import zipfile
import zlib

from .wheel_record import review as review_record, MAX_BYTES, MAX_FILES, MAX_MEMBER
from .wheel_tag_review import review_declarations as review_tags
from .wheel_spread_review import project, conflicts

MAX_WHEELS=64

def review(paths, *, max_member=MAX_MEMBER, expected_sha256=None):
    if type(max_member)!=int or not MAX_MEMBER<=max_member<=MAX_BYTES:raise ValueError("explicit member budget out of bounds")
    paths=[Path(p) for p in paths]
    if not 1<=len(paths)<=MAX_WHEELS or len({p.name for p in paths})!=len(paths):
        raise ValueError("explicit bounded wheel set with unique basenames required")
    if expected_sha256 is not None and set(expected_sha256)!={p.name for p in paths}:
        raise ValueError("selected wheel identity mismatch")
    total_bytes=expanded=members=excluded=0
    targets={}
    wheels=[]
    for path in sorted(paths,key=lambda p:p.name):
        if not path.is_file():raise ValueError("regular wheel required")
        with path.open("rb") as f:raw=f.read(MAX_BYTES-total_bytes+1)
        total_bytes+=len(raw)
        if total_bytes>MAX_BYTES:raise ValueError("combined archive byte limit")
        digest=hashlib.sha256(raw).hexdigest()
        if expected_sha256 is not None and digest!=expected_sha256[path.name]:raise ValueError("selected wheel bytes changed before projection")
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            expanded+=sum(i.file_size for i in archive.infolist())
            members+=len(archive.infolist())
            if expanded>MAX_BYTES or members>MAX_FILES:raise ValueError("combined expanded member budget")
            record=review_record(archive,max_member=max_member)
            tags=review_tags(archive,path.name,record)
            wheels.append({"wheel":path.name,"sha256":digest,
                           "record_matches":record["matched"],"tag_sets_match":tags["matched"]})
            if not (record["matched"] and tags["matched"]):continue
            destinations,ignored=project(archive)
            excluded+=ignored
            for dest,sources in destinations.items():
                targets.setdefault(dest,[]).extend({"wheel":path.name,"archive_path":src} for src in sources)
    complete=all(w["record_matches"] and w["tag_sets_match"] for w in wheels)
    overlaps,ancestry=conflicts(targets)
    if len(ancestry)>10000:raise ValueError("projected conflict report budget")
    for pair in ancestry:
        pair["file_sources"]=targets[pair["file"]]
        pair["descendant_sources"]=targets[pair["descendant"]]
    return {"scope":"selected_wheels_coinstalled_library_paths","matched":complete and not overlaps and not ancestry,
            "coverage_complete":complete,"max_member_bytes":max_member,"wheels":wheels,"library_archive_files":sum(map(len,targets.values())),
            "distinct_projected_files":len(targets),"excluded_nonlibrary_files":excluded,
            "same_destination":overlaps,"file_ancestor_conflicts":ancestry}

def inspect(paths, *, max_member=MAX_MEMBER, expected_sha256=None):
    try:return review(paths,max_member=max_member,expected_sha256=expected_sha256)
    except (OSError,ValueError,RuntimeError,csv.Error,zipfile.BadZipFile,NotImplementedError,zlib.error,EOFError,KeyError,RecursionError) as exc:
        raise ValueError("wheel set projection unavailable: "+type(exc).__name__) from exc
