"""Actual offline pip co-installation of independently valid fictional wheels."""
import base64
import csv
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from examples.wheel_tag_replay import write_variant
from packreceipt.wheel_review import inspect

A,B="packreceipt_set_a","packreceipt_set_b"
SHARED="receipt_demo_namespace/witness.txt"

def wheel(folder,name,files):
    dist=name+"-1.0";prefix=dist+".dist-info/"
    path=folder/(dist+"-py3-none-any.whl")
    source={prefix+"METADATA":f"Metadata-Version: 2.4\nName: {name}\nVersion: 1.0\n".encode(),
            prefix+"WHEEL":b"Wheel-Version: 1.0\nRoot-Is-Purelib: true\nTag: py3-none-any\n",
            prefix+"RECORD":b"",**files}
    write_variant(path,source,prefix+"RECORD")
    return path

def spread(name,dest,kind="purelib"):
    return f"{name}-1.0.data/{kind}/{dest}"

def installed_claims(root):
    rows=[]
    for name in (A,B):
        record=root/(name+"-1.0.dist-info")/"RECORD"
        with record.open(newline="",encoding="utf8") as f:
            for path,hash_,size in csv.reader(f):
                if not path.startswith("receipt_demo_namespace/"):continue
                file=root/path
                actual=file.read_bytes()
                digest="sha256="+base64.urlsafe_b64encode(hashlib.sha256(actual).digest()).decode().rstrip("=")
                rows.append((path,hash_==digest and size==str(len(actual))))
    return rows

def replay():
    cases={
        "disjoint_namespace":({SHARED:b"a"},{"receipt_demo_namespace/other.txt":b"b"},2,0),
        "different_root_bytes":({SHARED:b"a"},{SHARED:b"b"},1,1),
        "identical_root_bytes":({SHARED:b"same"},{SHARED:b"same"},1,0),
        "root_vs_spread":({SHARED:b"a"},{spread(B,SHARED):b"b"},1,1),
        "spread_vs_spread":({spread(A,SHARED):b"a"},{spread(B,SHARED,"platlib"):b"b"},1,1),
    }
    results={}
    env={**{k:v for k,v in os.environ.items() if not k.startswith("PIP_")},"PIP_CONFIG_FILE":os.devnull,
         "PIP_NO_INDEX":"1","PIP_DISABLE_PIP_VERSION_CHECK":"1","PYTHONNOUSERSITE":"1"}
    with TemporaryDirectory() as tmp:
        root=Path(tmp)
        for case,(a,b,count,wrong) in cases.items():
            folder=root/case;folder.mkdir()
            paths=[wheel(folder,A,a),wheel(folder,B,b)]
            before=[p.read_bytes() for p in paths]
            assert all(inspect(p,True,require_coinstalled_libs=True)["matched"] for p in paths)
            cmd=[sys.executable,"-S","-B","-m","packreceipt","wheel-set-review"]
            check=subprocess.run(cmd+list(map(str,paths)),cwd=Path(__file__).resolve().parents[1],capture_output=True,timeout=20)
            reverse=subprocess.run(cmd+list(map(str,reversed(paths))),cwd=Path(__file__).resolve().parents[1],capture_output=True,timeout=20)
            assert check.returncode==reverse.returncode==int(count!=2),(case,check.stdout,check.stderr)
            assert check.stdout==reverse.stdout
            evidence=json.loads(check.stdout)
            assert evidence["coverage_complete"] and len(evidence["same_destination"])==2-count,evidence
            # Native pip install is confined to a new temporary target.
            target=folder/"target"
            run=subprocess.run([sys.executable,"-m","pip","install","--no-index","--no-deps","--no-cache-dir","--no-compile",
                "--target",str(target),*map(str,paths)],env=env,cwd=folder,capture_output=True,timeout=60)
            assert run.returncode==0,(case,run.stdout,run.stderr)
            claims=installed_claims(target)
            assert len(claims)==2,(case,claims)
            distinct=len({path for path,_ in claims})
            error=sum(not match for _,match in claims)
            assert (distinct,error)==(count,wrong),(case,claims)
            assert list(target.glob("*.dist-info")) and len(list(target.glob("*.dist-info")))==2
            assert [p.read_bytes() for p in paths]==before
            results[case]={"individual_reviews_pass":True,"set_review_matches":evidence["matched"],"pip_exit":0,"installed_ownership_claims":len(claims),
                           "unique_claimed_paths":distinct,"hash_or_size_mismatch_claims":error}
    return {"cases":results,"network_index_used":False,"candidate_code_executed":False}
if __name__=="__main__":print(json.dumps(replay(),sort_keys=True,indent=2))
