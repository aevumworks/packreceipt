"""Reproduce equal wheel plans with different root/extra intent using actual offline pip."""
import hashlib,json,os,subprocess,sys,tempfile
from pathlib import Path
from examples.wheel_dependency_replay import wheel
from packreceipt.pip_intent_review import compare
from packreceipt.pip_plan_review import observed_plan
ROOT=Path(__file__).resolve().parents[1]

def run():
    with tempfile.TemporaryDirectory(prefix='pip-intent-') as td:
        p=Path(td);a=wheel(p,'receipt_extra_app','1.0','Provides-Extra: plot\nRequires-Dist: receipt-extra-dep; extra == "plot"\n');b=wheel(p,'receipt_extra_dep','1.0','')
        sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
        contract={'receipt-extra-app':{'version':'1.0','sha256':sha(a),'requested':True,'extras':['plot']},'receipt-extra-dep':{'version':'1.0','sha256':sha(b),'requested':True,'extras':[]}}
        identities={n:{k:x[k] for k in ('version','sha256')} for n,x in contract.items()}
        c=p/'contract.json';c.write_text(json.dumps(contract));cases=[]
        env={**{k:v for k,v in os.environ.items() if not k.startswith('PIP_')},'PIP_CONFIG_FILE':os.devnull,'PIP_NO_INDEX':'1','PIP_DISABLE_PIP_VERSION_CHECK':'1','PYTHONNOUSERSITE':'1'}
        for name,args,rc in [('approved',['receipt-extra-app[plot]','receipt-extra-dep'],0),('without_extra',['receipt-extra-app','receipt-extra-dep'],1),('dependency_only',['receipt-extra-app[plot]'],1),('unknown_extra',['receipt-extra-app[unknown]','receipt-extra-dep'],1),('normalized_reordered',['receipt-extra-dep','receipt-extra-app[PLOT]'],0)]:
            out=p/(name+'.json')
            r=subprocess.run([sys.executable,'-m','pip','install','--dry-run','--ignore-installed','--no-index','--no-cache-dir','--only-binary=:all:','--find-links',str(p),'--report',str(out),*args],capture_output=True,env=env,cwd=p,timeout=30)
            if r.returncode!=0:raise RuntimeError('offline pip failed')
            data=json.loads(out.read_bytes());expected=compare(contract,data)
            cmd=[sys.executable,'-S','-B','-m','packreceipt','pip-intent-review',str(c),str(out),'--require-contract-sha256',sha(c)]
            x=subprocess.run(cmd,cwd=ROOT,capture_output=True,timeout=20)
            if x.returncode!=rc or json.loads(x.stdout)['matched']!=expected['matched'] or not observed_plan(data)==identities:raise RuntimeError((name,x.returncode,x.stderr))
            cases.append({'case':name,'pip_exit':r.returncode,'same_wheel_roster':True,**{k:expected[k] for k in ('matched','requested_root_changed','requested_extras_changed','undeclared_requested_extras')}})
        return {'cases':cases,'network_index_used':False,'candidate_code_executed':False}
if __name__=='__main__':print(json.dumps(run(),sort_keys=True,indent=2))
