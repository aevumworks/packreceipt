"""Actual offline resolver plan + approved wheel bytes + coinstalled library preflight."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from examples.wheel_set_spread_replay import A,B,SHARED,wheel,spread

ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def report(paths,output,extra=()):
    env={**{k:v for k,v in os.environ.items() if not k.startswith("PIP_")},
         "PIP_CONFIG_FILE":os.devnull,"PIP_NO_INDEX":"1","PIP_DISABLE_PIP_VERSION_CHECK":"1","PYTHONNOUSERSITE":"1"}
    r=subprocess.run([sys.executable,"-m","pip","install","--dry-run","--ignore-installed","--no-index","--no-deps","--no-cache-dir","--only-binary=:all:",
        "--report",str(output),*extra,*map(str,paths)],cwd=output.parent,env=env,capture_output=True,timeout=60)
    assert r.returncode==0,r.stderr

def cli(contract,plan,house,args,expected):
    r=subprocess.run([sys.executable,"-S","-B","-m","packreceipt","pip-plan-review",str(contract),str(plan),
        "--require-contract-sha256",sha(contract),"--wheelhouse",str(house),*args],cwd=ROOT,capture_output=True,timeout=30)
    assert r.returncode==expected,(r.returncode,r.stdout,r.stderr)
    return json.loads(r.stdout) if r.stdout else None

def replay():
    results={}
    with TemporaryDirectory() as tmp:
        root=Path(tmp)
        for name,two in (("disjoint",{"other.txt":b"distinct"}),("collision",{spread(B,SHARED):b"other"})):
            current=root/name;current.mkdir();house=current/"wheels";house.mkdir()
            a=wheel(house,A,{SHARED:b"left"});b=wheel(house,B,two)
            contract=current/"contract.json";contract.write_text(json.dumps({
                A.replace("_","-"):{"version":"1.0","sha256":sha(a)},
                B.replace("_","-"):{"version":"1.0","sha256":sha(b)}},sort_keys=True),encoding="utf8")
            plan=current/"plan.json";report([a,b],plan)
            old=cli(contract,plan,house,[],0)
            checked=cli(contract,plan,house,["--require-coinstalled-libs"],int(name=="collision"))
            result=checked["library_projection"]
            assert old["matched"] and checked["plan_matched"] and checked["wheelhouse"]["matched"] and result["coverage_complete"]
            results[name]={"plan":True,"wheelhouse":True,"library":result["matched"],"collisions":len(result["same_destination"])}
            swapped=current/"swapped";shutil.copytree(house,swapped);wheel(swapped,B,{"new.txt":b"replacement"})
            rejected=cli(contract,plan,swapped,["--require-coinstalled-libs"],1)
            assert rejected["library_projection"]=={"matched":False,"status":"identity_gate_failed"}
            results[name+"_substitution"]={"plan":True,"wheelhouse":False,"library":"not_qualified"}
        raw=plan.read_bytes();doc=json.loads(raw);doc["install"]=doc["install"][:1]
        wrong=current/"wrong.json";wrong.write_text(json.dumps(doc),encoding="utf8")
        bad=cli(contract,wrong,house,["--require-coinstalled-libs"],1)
        assert bad["library_projection"]["status"]=="identity_gate_failed"
        results["plan_omission"]={"plan":False,"wheelhouse":True,"library":"not_qualified"}
    return {"cases":results,"native_pip_dry_run":True,"candidate_code_executed":False,"network_index_used":False}

if __name__=="__main__":print(json.dumps(replay(),sort_keys=True,indent=2))
