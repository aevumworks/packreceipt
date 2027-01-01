"""Docker Compose v5.8.1 config only, no engine/images/network runtime."""
import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

PIN="cf2713394ca63900da5d00e0be12045634cea93a504e1ab2f2ae24eed7f2d359"
ROOT=Path(__file__).resolve().parents[1]
BASE={"services":{"archive":{"image":"example.invalid/archive:1","volumes":[
    {"type":"volume","source":"data","target":"/srv/data"},
    {"type":"bind","source":"./imports","target":"/srv/imports","read_only":True}]}},
    "volumes":{"data":{}}}


def config(binary,root,model,project):
    root.mkdir(exist_ok=True)
    f=root/"compose.json";f.write_text(json.dumps(model),encoding="utf-8")
    out=subprocess.run([str(binary),"-p",project,"-f",str(f),"config","--format","json"],
        cwd=root,env={"PATH":os.defpath,"HOME":str(root),"DOCKER_HOST":"unix://"+str(root/"absent-engine.sock")},capture_output=True,timeout=20,check=True)
    return out.stdout


def trial(binary):
    binary=Path(binary).resolve()
    if hashlib.sha256(binary.read_bytes()).hexdigest()!=PIN:raise ValueError("binary digest mismatch")
    rows=[]
    with tempfile.TemporaryDirectory(prefix="compose-storage-demo-") as td:
        root=Path(td);a_root=root/"source";b_root=root/"relocated"
        for case in ("same","rename_project","stable_name","alias","relocate_bind","override_bind","read_only","volume_policy","subpath","target","anonymous"):
            a=copy.deepcopy(BASE);b=copy.deepcopy(BASE);p="personal";q=p;target=a_root
            if case=="rename_project":q="restored"
            if case in ("stable_name","alias"):
                a["volumes"]["data"]["name"]="persistent"
                b["volumes"]["data"]["name"]="persistent"
                q="restored"
            if case=="alias":
                b["volumes"]["alias"]=b["volumes"].pop("data");b["services"]["archive"]["volumes"][0]["source"]="alias"
            if case=="relocate_bind":target=b_root
            if case=="override_bind":b["services"]["archive"]["volumes"][1]["source"]="./incoming"
            if case=="read_only":b["services"]["archive"]["volumes"][1]["read_only"]=False
            if case=="volume_policy":b["volumes"]["data"]["driver_opts"]={"device":"/fictional/other","type":"none","o":"bind"}
            if case=="subpath":b["services"]["archive"]["volumes"][0]["volume"]={"subpath":"other"}
            if case=="target":b["services"]["archive"]["volumes"][1]["target"]="/srv/other"
            if case=="anonymous":b["services"]["archive"]["volumes"][0].pop("source")
            source=config(binary,a_root,a,p)
            candidate=config(binary,target,b,q)
            ref=root/"reference.json";out=root/"candidate.json"
            ref.write_bytes(source);out.write_bytes(candidate)
            pin=hashlib.sha256(source).hexdigest()
            for module in ("packreceipt","packreceipt.compose_storage_review"):
                command=[sys.executable,"-S","-B","-m",module]
                if module=="packreceipt":command+=["compose-storage-review"]
                r=subprocess.run(command+[str(ref),str(out),"--require-approved-sha256",pin],
                   cwd=ROOT,capture_output=True,timeout=20,check=False)
                verdict=json.loads(r.stdout)
                expected=0 if case in ("same","stable_name","alias") else 2 if case=="anonymous" else 1
                assert r.returncode==expected,(case,module,verdict)
                if case in ("rename_project","relocate_bind","override_bind","subpath"):assert verdict["endpoint_changes"]==1
                if case=="read_only":assert verdict["read_only_changes"]==1
                if case=="volume_policy":assert verdict["volume_policy_changes"]==1
                if case=="target":assert (verdict["missing_mounts"],verdict["added_mounts"])==(1,1)
                assert ref.read_bytes()==source and out.read_bytes()==candidate
                rows.append({"case":case,"entrypoint":module,"receipt":verdict})
    return {"compose":"v5.8.1","binary_sha256":PIN,"actual_config_calls":2*11,"records":rows,
            "scope":"invented config only, no daemon or container, input files unchanged by receipt"}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("binary",type=Path);a=p.parse_args()
    print(json.dumps(trial(a.binary),sort_keys=True,separators=(",",":")))
