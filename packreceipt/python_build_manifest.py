"""Bind an approved Python-build-standalone URL to a pinned release checksum list."""
import argparse
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import unquote,urlsplit
from .uv_python_candidate import read,unique

LINE=re.compile(r"([a-f0-9]{64})  ([A-Za-z0-9_.+\-]+)\Z")
TAG=re.compile(r"[0-9]{8}\Z")
SHA=re.compile(r"[a-f0-9]{64}\Z")


def selected_name(url):
    if not isinstance(url,str):raise ValueError("URL string required")
    u=urlsplit(url)
    if u.scheme!="https" or u.query or u.fragment or u.username or u.password:
        raise ValueError("exact upstream release URL required")
    if u.netloc=="releases.astral.sh":
        prefix="/github/python-build-standalone/releases/download/"
    elif u.netloc=="github.com":
        prefix="/astral-sh/python-build-standalone/releases/download/"
    else:raise ValueError("unsupported release host")
    if not u.path.startswith(prefix):raise ValueError("upstream release path")
    tail=u.path[len(prefix):].split("/")
    if len(tail)!=2 or not TAG.fullmatch(tail[0]):raise ValueError("explicit release tag")
    tag,name=tail[0],unquote(tail[1])
    if re.fullmatch(r"cpython-[0-9]+\.[0-9]+\.[0-9]+\+"+tag+r"-[A-Za-z0-9_.+\-]+\.tar\.(?:gz|zst)",name) is None:
        raise ValueError("ordinary stable CPython build basename matching release tag")
    return tag,name


def manifest_index(raw):
    if not isinstance(raw,bytes) or len(raw)>4*1024*1024:raise ValueError("manifest byte limit")
    found={}
    for line in raw.decode("ascii").splitlines():
        m=LINE.fullmatch(line)
        if not m or m[2] in found:raise ValueError("invalid or duplicate checksum declaration")
        found[m[2]]=m[1]
    if not found:raise ValueError("empty checksum list")
    return found


def review(url, manifest_tag, raw, pin):
    tag,name=selected_name(url)
    if tag!=manifest_tag or hashlib.sha256(raw).hexdigest()!=pin:
        raise ValueError("manifest release or digest differs")
    index=manifest_index(raw)
    return {"matched":name in index,"tag":tag,"filename":name,
            "declared_sha256":index.get(name),"manifest_sha256":pin,
            "scope":"release checksum declaration; payload bytes not verified"}


def file_digest(path):
    # Local trusted ordinary files only, never extract or execute.
    path=Path(path)
    if path.is_symlink() or not path.is_file():raise ValueError("ordinary file required")
    h=hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""):h.update(chunk)
    return h.hexdigest()


def review_path(selection,manifest,tag,pin,selection_pin,archive=None):
    raw_selection=read(selection)
    if hashlib.sha256(raw_selection).hexdigest()!=selection_pin:raise ValueError("selection pin")
    doc=json.loads(raw_selection,object_pairs_hook=unique)
    if not isinstance(doc,dict) or doc.get("status")!="selected" or not isinstance(doc.get("selected"),dict) or doc.get("approved_selection_matches") is False:
        raise ValueError("expected selected offline catalog receipt")
    result=review(doc["selected"]["url"],tag,read(manifest),pin)
    result["selection_sha256"]=selection_pin
    if archive is not None:
        actual=file_digest(archive)
        result["payload_sha256"]=actual
        result["payload_matches"]=result["declared_sha256"]==actual
        result["scope"]="declared checksum and local file bytes; no extraction or execution"
    return result


def exit_code(result):return int(not result["matched"] or result.get("payload_matches") is False)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("selection");p.add_argument("manifest");p.add_argument("--manifest-tag",required=True)
    p.add_argument("--require-manifest-sha256",required=True);p.add_argument("--require-selection-sha256",required=True);p.add_argument("--archive");a=p.parse_args()
    try:result=review_path(a.selection,a.manifest,a.manifest_tag,a.require_manifest_sha256,a.require_selection_sha256,a.archive)
    except (OSError,ValueError,TypeError,KeyError,RecursionError):
        print(json.dumps({"status":"unavailable"}));return 2
    print(json.dumps(result,sort_keys=True));return exit_code(result)

if __name__=="__main__":raise SystemExit(main())
