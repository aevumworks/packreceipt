"""Verify pinned OCI layer transport digests and ordered uncompressed DiffIDs."""
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import sys
import zlib

from .core import file_stamp, is_link
from .oci_platform_review import CONFIG, DIGEST, MANIFEST, read_descriptor, read_json

MAX_LAYER = 64 * 1024 * 1024
MAX_EXPANDED = 256 * 1024 * 1024
MAX_TOTAL = 512 * 1024 * 1024
MAX_LAYERS = 64
GZIP = {"application/vnd.oci.image.layer.v1.tar+gzip", "application/vnd.docker.image.rootfs.diff.tar.gzip"}
RAW = {"application/vnd.oci.image.layer.v1.tar"}


def entry(item):
    if (not isinstance(item,dict) or item.get("mediaType") not in GZIP|RAW or
            not isinstance(item.get("digest"),str) or not DIGEST.fullmatch(item["digest"]) or
            type(item.get("size")) is not int or not 0<item["size"]<=MAX_LAYER):
        raise ValueError("unsupported or unbounded layer descriptor")
    return item["digest"],item["size"]


def read_layer(path,expected_size):
    first=path.lstat()
    if is_link(first) or not stat.S_ISREG(first.st_mode) or first.st_size!=expected_size:
        raise ValueError("ordinary exact-size layer required")
    with path.open("rb") as stream:
        opened=os.fstat(stream.fileno())
        if file_stamp(opened)[:4]!=file_stamp(first)[:4]:
            raise ValueError("layer changed before reading")
        raw=stream.read(expected_size+1)
        if len(raw)!=expected_size or file_stamp(os.fstat(stream.fileno()))!=file_stamp(opened):
            raise ValueError("layer changed during reading")
    if file_stamp(path.lstat())!=file_stamp(first):
        raise ValueError("layer replaced during reading")
    return raw


def diffid(raw,media,budget):
    cap=min(MAX_EXPANDED,budget);h=hashlib.sha256();n=0
    with (gzip.GzipFile(fileobj=io.BytesIO(raw),mode="rb") if media in GZIP else io.BytesIO(raw)) as stream:
        while True:
            data=stream.read(min(1024*1024,cap-n+1))
            if not data:break
            n+=len(data)
            if n>cap:raise ValueError("expanded byte budget exceeded")
            h.update(data)
    return "sha256:"+h.hexdigest(),n


def review(manifest_path,metadata,layer_dir,pin):
    directory=Path(layer_dir);metadata=Path(metadata)
    for p in (directory,metadata):
        if is_link(p.lstat()) or not p.is_dir():raise ValueError("ordinary directory required")
    manifest,actual,_=read_json(manifest_path)
    if actual!=pin or manifest.get("schemaVersion")!=2 or manifest.get("mediaType") not in MANIFEST:
        raise ValueError("unpinned or unsupported manifest")
    config=read_descriptor(metadata,manifest.get("config"),CONFIG)
    root=config.get("rootfs");layers=manifest.get("layers")
    if not isinstance(root,dict) or root.get("type")!="layers":raise ValueError("unsupported rootfs")
    diff_ids=root.get("diff_ids")
    if (not isinstance(layers,list) or not isinstance(diff_ids,list) or len(layers)!=len(diff_ids) or
            not 1<=len(layers)<=MAX_LAYERS or any(not isinstance(d,str) or not DIGEST.fullmatch(d) for d in diff_ids)):
        raise ValueError("invalid layer/DiffID roster")
    declared=[entry(l) for l in layers]
    if sum(size for _,size in declared)>MAX_TOTAL:raise ValueError("compressed byte budget exceeded")
    result=[];total=0
    for index,(layer,(d,size),expected) in enumerate(zip(layers,declared,diff_ids)):
        raw=read_layer(directory/(d[7:]+".blob"),size)
        if "sha256:"+hashlib.sha256(raw).hexdigest()!=d:raise ValueError("layer transport digest mismatch")
        observed,expanded=diffid(raw,layer["mediaType"],MAX_TOTAL-total);total+=expanded
        result.append({"index":index,"descriptor_digest":d,"compressed_bytes":size,"uncompressed_bytes":expanded,
                       "declared_diff_id":expected,"observed_diff_id":observed,"matched":expected==observed})
    return {"matched":all(r["matched"] for r in result),"manifest_digest":actual,"layer_count":len(result),
            "tar_extracted":False,"image_executed":False,"layers":result}


def add_arguments(parser):
    parser.add_argument("manifest",type=Path);parser.add_argument("metadata",type=Path);parser.add_argument("layers",type=Path)
    parser.add_argument("--require-manifest-digest",required=True)


def run_args(args):
    try:result=review(args.manifest,args.metadata,args.layers,args.require_manifest_digest)
    except (OSError,ValueError,TypeError,EOFError,zlib.error,RecursionError):
        print("Invalid, incomplete, unsupported or unpinned OCI layer data.",file=sys.stderr);return 2
    print(json.dumps(result,sort_keys=True));return 0 if result["matched"] else 1
