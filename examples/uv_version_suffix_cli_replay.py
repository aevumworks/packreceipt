"""Validate native captured version cases through source, zipapp and installed wheel."""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from packreceipt import __version__
ROOT=Path(__file__).resolve().parents[1]

def encode(x):return (json.dumps(x,sort_keys=True,separators=(",",":"))+"\n").encode()
def run(report):
    native=json.loads(Path(report).read_bytes())
    rows=native["cases"]
    with tempfile.TemporaryDirectory(prefix="uv-suffix-cli-") as tmp:
        base=Path(tmp);dist=base/"dist";wheels=base/"wheels";wheels.mkdir()
        env={k:v for k,v in os.environ.items() if not k.startswith("PIP_")};env.update(PIP_CONFIG_FILE=os.devnull,PIP_NO_INDEX="1",PIP_DISABLE_PIP_VERSION_CHECK="1",PYTHONNOUSERSITE="1")
        for script,out in (("build_release.py",dist),("build_wheel.py",wheels)):
            subprocess.run([sys.executable,str(ROOT/"scripts"/script),"--out-dir",str(out)],cwd=ROOT,env=env,check=True,capture_output=True,timeout=120)
        wheel,=wheels.glob("*.whl");installed=base/"installed"
        subprocess.run([sys.executable,"-m","pip","install","--no-index","--no-deps","--target",str(installed),str(wheel)],cwd=base,env=env,check=True,capture_output=True,timeout=60)
        prefixes=[([sys.executable,"-S","-B","-m","packreceipt"],ROOT),
                  ([sys.executable,"-I",str(dist/f"packreceipt-{__version__}.pyz")],base),
                  ([sys.executable,"-I","-B","-c","import sys;sys.path.insert(0,sys.argv.pop(1));from packreceipt.__main__ import main;raise SystemExit(main())",str(installed)],base)]
        path=base/"批准版本.json";counts=Counter()
        def audit(raw,want,names,pin=None):
            data=raw if isinstance(raw,bytes) else encode(raw)
            path.write_bytes(data);pin=pin or hashlib.sha256(data).hexdigest()
            reports=[]
            for prefix,cwd in prefixes:
                proc=subprocess.run(prefix+["uv-version-suffix-review",str(path),"--require-contract-sha256",pin],cwd=cwd,env=env,capture_output=True,timeout=30)
                if proc.returncode!=want or path.read_bytes()!=data:raise RuntimeError((proc.returncode,proc.stdout,proc.stderr))
                r=json.loads(proc.stdout) if want!=2 else None
                if r is not None and r["outside_limit"]!=names:raise RuntimeError(r)
                reports.append(r)
            if reports[0]!=reports[1] or reports[0]!=reports[2]:raise RuntimeError("entrypoint mismatch")
            counts[f"exit{want}"]+=len(prefixes)
        def plan(versions):
            return {"schema":"uv-suffix-plan-v1","distributions":versions}
        all_versions={}
        outside=[]
        for i,(v,observed) in enumerate(sorted(rows.items())):
            name=f"fixture-{i:02d}";all_versions[name]=v
            if observed["uv_exact_wheel"] is not (not observed["preflight_outside"]):raise RuntimeError("native compatibility disagreement")
            want=int(observed["preflight_outside"]);audit(plan({name:v}),want,[name] if want else [])
            if want:outside.append(name)
        audit(plan(all_versions),1,outside)
        audit(plan({"fixture":"0.1.dev0"}),2,[],pin="0"*64)
        audit(plan({"fixture":"0.1"}),2,[])
        audit(plan({"Fixture":"0.1.dev1"}),2,[])
        audit(b'{"schema":"uv-suffix-plan-v1","schema":"x","distributions":{}}',2,[])
        return {"uv":native["uv"],"native_cases":len(rows),"entrypoints":["source","zipapp","installed_wheel"],"decisions":dict(counts),"total":sum(counts.values())}
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("report");a=p.parse_args()
    print(json.dumps(run(a.report),sort_keys=True,indent=2))
