"""Verify a pinned, explicitly scoped OCI layout delivery of reachable manifests."""
import hashlib
from pathlib import Path

from .core import is_link
from .oci_platform_review import read_json, descriptor, platform, INDEX, MANIFEST, CONFIG, MAX_ENTRIES, DIGEST
from .oci_layer_review import entry, read_layer

MAX_TOTAL = 128 * 1024 * 1024


class Layout:
    def __init__(self,path,ref):
        self.path=Path(path)
        self.blobs=self.path/"blobs"/"sha256"
        for folder in (self.path,self.path/"blobs",self.blobs):
            if is_link(folder.lstat()) or not folder.is_dir():
                raise ValueError("ordinary layout directories required")
        layout,_,_=read_json(self.path/"oci-layout")
        if layout.get("imageLayoutVersion")!="1.0.0":
            raise ValueError("unsupported OCI layout")
        root,_,_=read_json(self.path/"index.json")
        entries=root.get("manifests")
        if root.get("schemaVersion")!=2 or not isinstance(entries,list) or not 1<=len(entries)<=MAX_ENTRIES:
            raise ValueError("unsupported layout root")
        selected=[]
        for row in entries:
            if not isinstance(row,dict) or not isinstance(row.get("annotations",{}),dict):
                raise ValueError("unsupported layout tag")
            if row.get("annotations",{}).get("org.opencontainers.image.ref.name")==ref:
                selected.append(row)
        if len(selected)!=1:
            raise ValueError("missing or ambiguous layout reference")
        self.selected=selected[0]
        self.digest,_=descriptor(self.selected,INDEX|MANIFEST)
        self.total=0

    def metadata(self,item,allowed):
        digest,size=descriptor(item,allowed)
        obj,actual,n=read_json(self.blobs/digest[7:])
        if (actual,n)!=(digest,size) or ("mediaType" in obj and obj["mediaType"]!=item["mediaType"]):
            raise ValueError("metadata identity mismatch")
        return obj

    def manifest(self,item):
        digest,_=descriptor(item,MANIFEST)
        obj=self.metadata(item,MANIFEST)
        cfg=self.metadata(obj.get("config"),CONFIG)
        declared=platform(cfg)
        if "unknown" in (declared["os"],declared["architecture"]):
            raise ValueError("unsupported unknown platform")
        if "platform" in item:
            advertised=platform(item["platform"])
            if any(declared.get(k)!=v for k,v in advertised.items()):
                raise ValueError("index/config platform mismatch")
        layers=obj.get("layers")
        if obj.get("schemaVersion")!=2 or not isinstance(layers,list) or not 1<=len(layers)<=64:
            raise ValueError("unsupported direct image manifest")
        for layer in layers:
            d,size=entry(layer)
            self.total+=size
            if self.total>MAX_TOTAL:
                raise ValueError("layer review byte budget")
            raw=read_layer(self.blobs/d[7:],size)
            if "sha256:"+hashlib.sha256(raw).hexdigest()!=d:
                raise ValueError("reachable transport blob identity mismatch")
        return {"manifest":digest,"platform":declared,"config":obj["config"]["digest"],"layer_count":len(layers)}

    def roster(self):
        if self.selected["mediaType"] in MANIFEST:
            return [self.manifest(self.selected)]
        index=self.metadata(self.selected,INDEX)
        rows=index.get("manifests")
        if index.get("schemaVersion")!=2 or not isinstance(rows,list) or not 1<=len(rows)<=MAX_ENTRIES:
            raise ValueError("unsupported direct manifest roster")
        result=[]
        for row in rows:
            if not isinstance(row,dict) or "platform" not in row:
                raise ValueError("explicit direct platform required")
            result.append(self.manifest(row))
        if len({r["manifest"] for r in result})!=len(result):
            raise ValueError("duplicate manifest identity")
        return result


def review(source,destination,ref,pin,only_manifest=None):
    if not DIGEST.fullmatch(pin) or (only_manifest is not None and not DIGEST.fullmatch(only_manifest)):
        raise ValueError("digest pin required")
    approved=Layout(source,ref)
    if approved.digest!=pin:
        raise ValueError("approved reference digest mismatch")
    expected=approved.roster()
    if only_manifest is not None:
        expected=[r for r in expected if r["manifest"]==only_manifest]
        if len(expected)!=1:
            raise ValueError("selected child not in approved roster")
    delivered=Layout(destination,ref)
    actual=delivered.roster()
    expected_digest=only_manifest if only_manifest is not None else pin
    return {"matched":expected==actual and delivered.digest==expected_digest,
            "scope":"single_explicit_manifest" if only_manifest is not None else "entire_selected_reference",
            "approved_reference_digest":pin,"expected_reference_digest":expected_digest,
            "delivered_reference_digest":delivered.digest,"expected":expected,"delivered":actual,
            "missing_manifest_digests":sorted({x["manifest"] for x in expected}-{x["manifest"] for x in actual}),
            "extra_manifest_digests":sorted({x["manifest"] for x in actual}-{x["manifest"] for x in expected}),
            "reachable_transport_digests_verified":True,"diffids_verified":False,"images_executed":False}


def add_arguments(parser):
    parser.add_argument("source",type=Path)
    parser.add_argument("destination",type=Path)
    parser.add_argument("--ref",required=True)
    parser.add_argument("--require-source-digest",required=True)
    scope=parser.add_mutually_exclusive_group(required=True)
    scope.add_argument("--all",action="store_true")
    scope.add_argument("--only-manifest")


def run_args(args):
    import json
    import sys
    try:
        result=review(args.source,args.destination,args.ref,args.require_source_digest,args.only_manifest)
    except (OSError,ValueError,TypeError,RecursionError):
        print("Invalid, missing, unsupported or unpinned OCI layout evidence.",file=sys.stderr)
        return 2
    print(json.dumps(result,sort_keys=True))
    return int(not result["matched"])
