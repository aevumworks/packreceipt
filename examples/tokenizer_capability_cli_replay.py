"""Exercise pinned token capability acceptance through source, zipapp and installed wheel."""
import copy,hashlib,json,os,subprocess,sys,tempfile
from collections import Counter
from pathlib import Path
from packreceipt import __version__
ROOT=Path(__file__).resolve().parents[1]
def encode(x):return (json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=True)+"\n").encode()
def run():
    with tempfile.TemporaryDirectory(prefix="token-capability-cli-") as tmp:
        base=Path(tmp);dist=base/"dist";wheels=base/"wheels";wheels.mkdir()
        env={k:v for k,v in os.environ.items() if not k.startswith("PIP_")};env.update(PIP_CONFIG_FILE=os.devnull,PIP_NO_INDEX="1",PIP_DISABLE_PIP_VERSION_CHECK="1",PYTHONNOUSERSITE="1")
        for script,out in (("build_release.py",dist),("build_wheel.py",wheels)):
            subprocess.run([sys.executable,str(ROOT/"scripts"/script),"--out-dir",str(out)],cwd=ROOT,env=env,check=True,capture_output=True,timeout=120)
        wheel,=wheels.glob("*.whl");installed=base/"installed"
        subprocess.run([sys.executable,"-m","pip","install","--no-index","--no-deps","--target",str(installed),str(wheel)],cwd=base,env=env,check=True,capture_output=True,timeout=60)
        prefixes=[([sys.executable,"-S","-B","-m","packreceipt"],ROOT),([sys.executable,"-I",str(dist/f"packreceipt-{__version__}.pyz")],base),([sys.executable,"-I","-B","-c","import sys;sys.path.insert(0,sys.argv.pop(1));from packreceipt.__main__ import main;raise SystemExit(main())",str(installed)],base)]
        approved=base/"批准.json";candidate=base/"结果.json";count=Counter()
        def trial(p,c,code,pin=None):
            approved.write_bytes(p);candidate.write_bytes(c);pin=pin or hashlib.sha256(p).hexdigest();reports=[]
            for prefix,cwd in prefixes:
                r=subprocess.run(prefix+["tokenizer-capability-review",str(approved),str(candidate),"--require-approved-sha256",pin],cwd=cwd,env=env,capture_output=True,timeout=30)
                if r.returncode!=code or approved.read_bytes()!=p or candidate.read_bytes()!=c:raise ValueError(str((r.returncode,r.stderr)))
                result=json.loads(r.stdout) if code!=2 else None
                reports.append(result)
            if reports[0]!=reports[1] or reports[0]!=reports[2]:raise ValueError("entrypoint mismatch")
            count[f"exit{code}"]+=3
        p=(ROOT/"examples"/"tokenizer-capability-plan.json").read_bytes()
        for version in ("0222","0232","101"):
            c=(ROOT/"examples"/f"tokenizer-capability-{version}-capture.json").read_bytes()
            trial(p,c,0 if version=="0222" else 1)
        c=(ROOT/"examples"/"tokenizer-capability-0222-capture.json").read_bytes()
        obj=json.loads(c)
        changed=copy.deepcopy(obj);changed["pairs"][0]["span"]["source_index"]=0;trial(p,encode(changed),1)
        changed=copy.deepcopy(obj);changed["windows"][0]["windows"]=[changed["windows"][0]["leading_ids"]];trial(p,encode(changed),1)
        changed=copy.deepcopy(obj);changed["windows"][0]["windows"]=None;trial(p,encode(changed),1)
        changed=copy.deepcopy(obj);changed["pairs"][0]["source_sha256"][0]="0"*64;trial(p,encode(changed),2)
        changed=copy.deepcopy(obj);changed["pairs"].pop();trial(p,encode(changed),2)
        changed=copy.deepcopy(obj);changed["pairs"].append(changed["pairs"][0]);trial(p,encode(changed),2)
        trial(p,c,2,pin="0"*64)
        p=(ROOT/"examples"/"tokenizer-template-plan.json").read_bytes()
        for version,mode,code in (("0222","configured",0),("0232","configured",1),("0232","manual",0),("0232","naive",1),("101","configured",1)):
            c=(ROOT/"examples"/f"tokenizer-template-{version}-{mode}-capture.json").read_bytes()
            trial(p,c,code)
        c=(ROOT/"examples"/"tokenizer-template-0222-configured-capture.json").read_bytes();obj=json.loads(c)
        changed=copy.deepcopy(obj);changed["windows"][0]["windows"][1]["special_mask"][0]=0;trial(p,encode(changed),1)
        changed=copy.deepcopy(obj);changed["windows"][0]["leading"]["special_mask"]=None;changed["windows"][0]["windows"][0]["special_mask"]=None;trial(p,encode(changed),1)
        changed=copy.deepcopy(obj);changed["schema"]="token-capability-capture-v1";trial(p,encode(changed),2)
        return {"decisions":dict(count),"entrypoints":["source","zipapp","installed_wheel"],"total":sum(count.values())}
if __name__=="__main__":print(json.dumps(run(),sort_keys=True,indent=2))
