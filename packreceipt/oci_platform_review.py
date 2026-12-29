"""Review pinned OCI/Docker index-to-config platform metadata, without layers."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys

from .core import file_stamp, is_link
from .generation_stop_review import _pairs, _nonfinite

MAX_BYTES = 1024 * 1024
MAX_ENTRIES = 256
DIGEST = re.compile(r"sha256:[0-9a-f]{64}\Z")
INDEX = {"application/vnd.oci.image.index.v1+json", "application/vnd.docker.distribution.manifest.list.v2+json"}
MANIFEST = {"application/vnd.oci.image.manifest.v1+json", "application/vnd.docker.distribution.manifest.v2+json"}
CONFIG = {"application/vnd.oci.image.config.v1+json", "application/vnd.docker.container.image.v1+json"}


def read_json(path):
    path = Path(path)
    first = path.lstat()
    if is_link(first) or not stat.S_ISREG(first.st_mode) or first.st_size > MAX_BYTES:
        raise ValueError("ordinary bounded metadata file required")
    with path.open("rb") as stream:
        opened = os.fstat(stream.fileno())
        if file_stamp(opened)[:4] != file_stamp(first)[:4]:
            raise ValueError("metadata changed before reading")
        raw = stream.read(MAX_BYTES+1)
        if len(raw) != first.st_size or len(raw)>MAX_BYTES or file_stamp(os.fstat(stream.fileno())) != file_stamp(opened):
            raise ValueError("metadata changed during reading")
    if file_stamp(path.lstat()) != file_stamp(first):
        raise ValueError("metadata replaced during reading")
    obj = json.loads(raw, object_pairs_hook=_pairs, parse_constant=_nonfinite)
    if not isinstance(obj, dict):
        raise ValueError("metadata object required")
    return obj, "sha256:"+hashlib.sha256(raw).hexdigest(), len(raw)


def descriptor(item, allowed):
    if (not isinstance(item,dict) or item.get("mediaType") not in allowed or
            not isinstance(item.get("digest"),str) or not DIGEST.fullmatch(item["digest"]) or
            type(item.get("size")) is not int or not 0 < item["size"] <= MAX_BYTES):
        raise ValueError("unsupported metadata descriptor")
    return item["digest"], item["size"]


def read_descriptor(directory, item, allowed):
    digest,size=descriptor(item,allowed)
    obj,actual,n=read_json(directory/(digest[7:]+".json"))
    if (actual,n)!=(digest,size) or ("mediaType" in obj and obj["mediaType"]!=item["mediaType"]):
        raise ValueError("metadata digest, size or media type mismatch")
    return obj


def platform(item):
    if not isinstance(item,dict):
        raise ValueError("platform object required")
    result={}
    for k in ("os","architecture","variant"):
        if k not in item and k=="variant":
            continue
        v=item.get(k)
        if not isinstance(v,str) or not re.fullmatch(r"[a-zA-Z0-9_.-]{1,128}",v):
            raise ValueError("invalid platform declaration")
        result[k]=v
    return result


def review(index_path, metadata_directory, pin):
    directory=Path(metadata_directory)
    if is_link(directory.lstat()) or not directory.is_dir():
        raise ValueError("ordinary metadata directory required")
    index,actual,_=read_json(index_path)
    if actual!=pin or index.get("schemaVersion")!=2 or index.get("mediaType") not in INDEX:
        raise ValueError("unpinned or unsupported image index")
    entries=index.get("manifests")
    if not isinstance(entries,list) or not 1<=len(entries)<=MAX_ENTRIES:
        raise ValueError("invalid index roster")
    rows=[]
    for entry in entries:
        digest,_=descriptor(entry,MANIFEST)
        advertised=platform(entry.get("platform"))
        annotation=entry.get("annotations",{})
        if not isinstance(annotation,dict):
            raise ValueError("invalid descriptor annotations")
        if (advertised.get("os")==advertised.get("architecture")=="unknown" and
                annotation.get("vnd.docker.reference.type")=="attestation-manifest"):
            rows.append({"manifest":digest,"advertised":advertised,"status":"excluded_attestation"})
            continue
        if "unknown" in (advertised["os"],advertised["architecture"]):
            raise ValueError("unsupported unknown platform")
        m=read_descriptor(directory,entry,MANIFEST)
        if m.get("schemaVersion")!=2 or not isinstance(m.get("layers"),list):
            raise ValueError("invalid image manifest")
        cfg=read_descriptor(directory,m.get("config"),CONFIG)
        declared=platform(cfg)
        mismatches=[k for k in ("os","architecture") if advertised[k]!=declared[k]]
        variant="not_advertised"
        if "variant" in advertised:
            variant="unproven" if "variant" not in declared else ("match" if advertised["variant"]==declared["variant"] else "mismatch")
            if variant=="mismatch": mismatches.append("variant")
        status="mismatch" if mismatches else ("variant_unproven" if variant=="unproven" else "match")
        rows.append({"manifest":digest,"config":m["config"]["digest"],"advertised":advertised,"declared":declared,
                     "status":status,"mismatches":mismatches,"variant":variant,"layer_count":len(m["layers"])})
    runnable=[r for r in rows if r["status"]!="excluded_attestation"]
    if not runnable:
        raise ValueError("no runnable metadata reviewed")
    return {"matched":all(r["status"]=="match" for r in runnable),"index_digest":actual,
            "runnable_count":len(runnable),"excluded_attestations":len(rows)-len(runnable),
            "layers_verified":False,"images_executed":False,"rows":rows}


def add_arguments(parser):
    parser.add_argument("index",type=Path)
    parser.add_argument("metadata",type=Path)
    parser.add_argument("--require-index-digest",required=True)


def run_args(args):
    try:
        result=review(args.index,args.metadata,args.require_index_digest)
    except (OSError,ValueError,TypeError,RecursionError):
        print("Invalid, incomplete or unpinned OCI metadata.",file=sys.stderr)
        return 2
    print(json.dumps(result,sort_keys=True))
    return 0 if result["matched"] else 1
