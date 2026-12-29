"""Real offline uv compile plans against a declared stable wheel roster."""
import argparse,hashlib,json,os,re,subprocess,tempfile,zipfile
from pathlib import Path
from examples.wheel_dependency_replay import wheel
from packreceipt.uv_lock_review import observed_lock,review
ROOT=Path(__file__).resolve().parents[1]

def replay(binary,capture=None):
    version=subprocess.check_output([binary,'--version'],text=True).split()[1];results={}
    with tempfile.TemporaryDirectory() as td:
        root=Path(td);pool=root/'pool';pool.mkdir();cache=root/'cache';cache.mkdir()
        declarations=[('fixturearray','2.6.0',''),('fixturearray','2.5.5',''),('fixturejit','0.68.1','Requires-Dist: fixturearray<2.6\n'),('fixturejit','0.68.0','Requires-Dist: fixturearray<2.6\n'),('fixturejit','0.67.0','Requires-Dist: fixturearray<2.6\n'),('fixturejit','0.63.0b1',''),('fixturejit','0.53.1',''),('fixturesparse','1.0','Requires-Dist: fixturejit\n')]
        wheels={}
        for name,v,req in declarations:
            file=wheel(pool,name,v,req)
            # Normalize zip timestamps to make the fixture hashes reproducible.
            with zipfile.ZipFile(file) as src:parts={n:src.read(n) for n in src.namelist()}
            with zipfile.ZipFile(file,'w') as dst:
                for n,data in sorted(parts.items()):dst.writestr(zipfile.ZipInfo(n,(2020,1,1,0,0,0)),data)
            wheels[name,v]=hashlib.sha256(file.read_bytes()).hexdigest()
        approved={'fixturearray':'2.5.5','fixturejit':'0.68.1','fixturesparse':'1.0'}
        plan=root/'approved.json';plan.write_text(json.dumps({n:{'version':v,'sha256':wheels[n,v]} for n,v in approved.items()},sort_keys=True),encoding='utf8');pin=hashlib.sha256(plan.read_bytes()).hexdigest()
        floor=root/'floor.txt';floor.write_text('fixturejit>=0.61\n');exact=root/'exact.txt';exact.write_text('fixturejit==0.68.1\nfixturearray==2.5.5\n')
        env={k:v for k,v in os.environ.items() if not k.startswith(('UV_','PIP_'))};env['UV_NO_PROGRESS']='1'
        for name,options in [('unconstrained',[]),('floor',['-c',str(floor)]),('floor_stable',['-c',str(floor),'--prerelease','disallow']),('exact',['-c',str(exact)])]:
            rows=[]
            for order in ('fixturearray\nfixturesparse\n','fixturesparse\nfixturearray\n'):
                cmd=[binary,'pip','compile','--no-config','--offline','--cache-dir',str(cache),'--no-index','--find-links',str(pool),'--python-version','3.14','--no-python-downloads','--only-binary',':all:','--no-header','--no-annotate','--generate-hashes',*options,'-']
                proc=subprocess.run(cmd,input=order.encode(),capture_output=True,cwd=root,env=env,timeout=30)
                assert proc.returncode==0,proc.stderr.decode(errors='replace')
                lock=observed_lock(proc.stdout);assert all(row['sha256']==wheels[n,row['version']] for n,row in lock.items())
                receipt=review(plan,proc.stdout,pin);selected={n:row['version'] for n,row in lock.items()}
                assert receipt['matched']==(name in ('floor_stable','exact'))
                if capture is not None:capture(name,order,plan.read_bytes(),proc.stdout,receipt['matched'])
                rows.append({'order':order.splitlines(),'versions':selected,'hashes_match_local_wheels':True,'approved_roster_matches':receipt['matched']})
            results[name]=rows
        return {'uv':version,'target_python':'3.14','offline':True,'only_binary':True,'candidate_code_executed':False,'cases':results}
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--uv',default='uv');a=p.parse_args();print(json.dumps(replay(a.uv),sort_keys=True,indent=2))
