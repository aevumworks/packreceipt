"""Create tiny fictional OCI layouts, optionally replay native Skopeo locally."""
import argparse
import gzip
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from packreceipt.oci_layout_delivery import review


def encode(obj):
    return json.dumps(obj,sort_keys=True,separators=(",",":")).encode()


def digest(data):
    return "sha256:"+hashlib.sha256(data).hexdigest()


def build(root,wrong_diffid=False):
    root=Path(root)
    blobs=root/"blobs"/"sha256"
    blobs.mkdir(parents=True)
    def blob(data,media):
        sha=digest(data)
        (blobs/sha[7:]).write_bytes(data)
        return {"mediaType":media,"digest":sha,"size":len(data)}
    def image(arch):
        out=io.BytesIO()
        with tarfile.open(fileobj=out,mode="w") as tar:
            data=("synthetic "+arch+"\n").encode()
            info=tarfile.TarInfo("fixture.txt")
            info.size=len(data)
            tar.addfile(info,io.BytesIO(data))
        raw=out.getvalue()
        l=blob(gzip.compress(raw,mtime=0),"application/vnd.oci.image.layer.v1.tar+gzip")
        cfg=blob(encode({"architecture":arch,"os":"linux","rootfs":{"type":"layers","diff_ids":["sha256:"+"0"*64 if wrong_diffid and arch=="arm64" else digest(raw)]},"config":{}}),"application/vnd.oci.image.config.v1+json")
        m=blob(encode({"schemaVersion":2,"mediaType":"application/vnd.oci.image.manifest.v1+json","config":cfg,"layers":[l]}),"application/vnd.oci.image.manifest.v1+json")
        m["platform"]={"os":"linux","architecture":arch}
        return m
    rows=[image("amd64"),image("arm64")]
    idx=blob(encode({"schemaVersion":2,"mediaType":"application/vnd.oci.image.index.v1+json","manifests":rows}),"application/vnd.oci.image.index.v1+json")
    idx["annotations"]={"org.opencontainers.image.ref.name":"fixture"}
    (root/"oci-layout").write_bytes(encode({"imageLayoutVersion":"1.0.0"}))
    (root/"index.json").write_bytes(encode({"schemaVersion":2,"manifests":[idx]}))
    return idx,rows


def run_native(binary):
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp).resolve()
        source=p/"source"
        idx,rows=build(source)
        # Only the generated local unsigned fictional source is accepted.
        # This file is temporary; never changes global container policy.
        policy=p/"policy.json"
        policy.write_bytes(encode({"default":[{"type":"reject"}],"transports":{"oci":{str(source):[{"type":"insecureAcceptAnything"}]}}}))
        results={}
        for name,flags in (("system",[]),("all",["--all"])):
            dst=p/name
            command=[binary,"--policy",str(policy),"--override-os","linux","--override-arch","amd64","copy",*flags,"--preserve-digests",f"oci:{source}:fixture",f"oci:{dst}:fixture"]
            completed=subprocess.run(command,capture_output=True,timeout=20)
            if completed.returncode:
                raise SystemExit("local Skopeo copy failed")
            full=review(source,dst,"fixture",idx["digest"])
            single=review(source,dst,"fixture",idx["digest"],rows[0]["digest"])
            results[name]={"copy_exit":completed.returncode,"all_contract":full,"single_contract":single}
        if [results[n][s]["matched"] for n in ("system","all") for s in ("all_contract","single_contract")]!=[False,True,True,False]:
            raise SystemExit("native copy outcomes differ from expected scope")
        wrong=p/"wrong-source"
        wrong_idx,_=build(wrong,wrong_diffid=True)
        wrong_policy=p/"wrong-policy.json"
        wrong_policy.write_bytes(encode({"default":[{"type":"reject"}],"transports":{"oci":{str(wrong):[{"type":"insecureAcceptAnything"}]}}}))
        dst=p/"wrong-all"
        command=[binary,"--policy",str(wrong_policy),"--override-os","linux","--override-arch","amd64","copy","--all","--preserve-digests",f"oci:{wrong}:fixture",f"oci:{dst}:fixture"]
        completed=subprocess.run(command,capture_output=True,timeout=20)
        if completed.returncode:
            raise SystemExit("synthetic DiffID local copy was refused")
        transport=review(wrong,dst,"fixture",wrong_idx["digest"])
        strict=review(wrong,dst,"fixture",wrong_idx["digest"],verify_diffids=True)
        good=review(source,p/"all","fixture",idx["digest"],verify_diffids=True)
        if not transport["matched"] or strict["matched"] or not good["matched"]:
            raise SystemExit("unexpected DiffID layer evidence")
        print(json.dumps({"version":subprocess.check_output([binary,"--version"],text=True).strip(),"results":results,
                          "diffid_control":{"copy_exit":completed.returncode,"transport":transport,"strict":strict,"correct":good}},sort_keys=True))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skopeo",required=True)
    run_native(parser.parse_args().skopeo)
