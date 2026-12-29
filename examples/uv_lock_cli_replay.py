"""Actual uv compile captures through source, portable zipapp and installed wheel."""
import argparse,hashlib,json,os,subprocess,sys,tempfile
from pathlib import Path
from collections import Counter
from packreceipt import __version__
from examples.uv_plan_policy_replay import replay
ROOT=Path(__file__).resolve().parents[1]

def run(binary):
    with tempfile.TemporaryDirectory(prefix='uv-lock-cli-') as td:
        base=Path(td);dist=base/'dist';wheels=base/'wheels';wheels.mkdir()
        env={k:v for k,v in os.environ.items() if not k.startswith('PIP_')};env.update(PIP_CONFIG_FILE=os.devnull,PIP_NO_INDEX='1',PIP_DISABLE_PIP_VERSION_CHECK='1',PYTHONNOUSERSITE='1')
        for script,out in [('build_release.py',dist),('build_wheel.py',wheels)]:subprocess.run([sys.executable,str(ROOT/'scripts'/script),'--out-dir',str(out)],cwd=ROOT,env=env,check=True,capture_output=True,timeout=120)
        wheel,=wheels.glob('*.whl');installed=base/'installed'
        subprocess.run([sys.executable,'-m','pip','install','--no-index','--no-deps','--target',str(installed),str(wheel)],cwd=base,env=env,check=True,capture_output=True,timeout=60)
        prefixes=[([sys.executable,'-S','-B','-m','packreceipt'],ROOT),([sys.executable,'-I',str(dist/f'packreceipt-{__version__}.pyz')],base),([sys.executable,'-I','-B','-c','import sys;sys.path.insert(0,sys.argv.pop(1));from packreceipt.__main__ import main;raise SystemExit(main())',str(installed)],base)]
        p,f=base/'批准计划.json',base/'实际计划.txt';counts=Counter();source=[]
        def audit(name,approved,lock,pin,want):
            p.write_bytes(approved);f.write_bytes(lock);reports=[]
            for prefix,cwd in prefixes:
                proc=subprocess.run(prefix+['uv-lock-review',str(p),str(f),'--require-contract-sha256',pin],cwd=cwd,env=env,capture_output=True,timeout=30)
                assert proc.returncode==want and p.read_bytes()==approved and f.read_bytes()==lock,(name,proc.returncode,proc.stderr)
                reports.append(json.loads(proc.stdout) if want!=2 else None)
            assert reports[0]==reports[1]==reports[2];counts[f'exit{want}']+=len(prefixes)
        def capture(name,order,approved,lock,matched):
            pin=hashlib.sha256(approved).hexdigest();audit(name,approved,lock,pin,int(not matched))
            if matched:source.append((approved,lock,pin))
        native=replay(binary,capture=capture)
        approved,lock,pin=source[0]
        audit('stale',approved,lock,'0'*64,2)
        audit('duplicate',approved,lock+lock,pin,2)
        # Alter one hash without changing the selected version.
        import re
        match=re.search(rb'--hash=sha256:([a-f0-9]{64})',lock);wrong=lock[:match.start(1)]+b'0'*64+lock[match.end(1):]
        audit('wrong_hash',approved,wrong,pin,1)
        return {'uv':native['uv'],'native_cases':8,'entrypoints':['source','zipapp','installed_wheel'],'decisions':dict(counts),'total':sum(counts.values())}
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--uv',default='uv');a=p.parse_args();print(json.dumps(run(a.uv),sort_keys=True,indent=2))
