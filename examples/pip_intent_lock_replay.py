"""Actual pip 26.3 local dry-run of a root-plus-constraints intent lock."""
import hashlib,json,os,subprocess,sys,tempfile
from pathlib import Path
from examples.wheel_dependency_replay import wheel
from packreceipt.pip_intent_review import compare
from packreceipt.pip_plan_review import observed_plan

ROOT=Path(__file__).resolve().parents[1]
def run():
    with tempfile.TemporaryDirectory(prefix='pip-intent-lock-') as td:
        p=Path(td);sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
        dep=wheel(p,'receipt_extra_dep','1.0','');rows=[]
        env={**{k:v for k,v in os.environ.items() if not k.startswith('PIP_')},'PIP_CONFIG_FILE':os.devnull,'PIP_NO_INDEX':'1','PIP_DISABLE_PIP_VERSION_CHECK':'1','PYTHONNOUSERSITE':'1'}
        for i,spec in enumerate(('','>=1.0','==1.0')):
            app=wheel(p,'receipt_extra_app','1.0',f'Provides-Extra: plot\nRequires-Dist: receipt-extra-dep{spec}; extra == "plot"\n')
            contract={'receipt-extra-app':{'version':'1.0','sha256':sha(app),'requested':True,'extras':['plot']},'receipt-extra-dep':{'version':'1.0','sha256':sha(dep),'requested':False,'extras':[]}}
            c=p/f'contract-{i}.json';c.write_text(json.dumps(contract));out=p/f'lock-{i}'
            cmd=[sys.executable,'-S','-B','-m','packreceipt','pip-intent-lock',str(c),'--require-contract-sha256',sha(c),'--out-dir',str(out)]
            subprocess.run(cmd,cwd=ROOT,capture_output=True,check=True,timeout=20)
            flat=out/'flat.txt';flat.write_bytes((out/'roots.txt').read_bytes()+(out/'constraints.txt').read_bytes())
            for label,args,rc in [('compiled',['-r',str(out/'roots.txt'),'-c',str(out/'constraints.txt')],0),('flat',['-r',str(flat)],0),('root_only',['-r',str(out/'roots.txt')],1)]:
                report=out/(label+'.json');r=subprocess.run([sys.executable,'-m','pip','install','--dry-run','--ignore-installed','--no-index','--no-cache-dir','--only-binary=:all:','--find-links',str(p),'--report',str(report),'--require-hashes',*args],env=env,cwd=p,capture_output=True,timeout=30)
                if r.returncode!=rc:raise RuntimeError((spec,label,r.returncode,r.stderr.decode()[-500:]))
                matched=None;identity=None;root_changed=None
                if r.returncode==0:
                    data=json.loads(report.read_bytes());v=compare(contract,data);matched=v['matched'];root_changed=v['requested_root_changed'];identity=observed_plan(data)=={n:{k:x[k] for k in ('version','sha256')} for n,x in contract.items()}
                    if not identity or matched!=(label=='compiled'):raise RuntimeError('unexpected native intent')
                rows.append({'dependency_specifier':spec,'mode':label,'pip_exit':r.returncode,'identity_matches':identity,'intent_matches':matched,'requested_root_changed':root_changed})
        return {'cases':rows,'network_index_used':False,'candidate_code_executed':False}
if __name__=='__main__':print(json.dumps(run(),sort_keys=True,indent=2))
