"""Install five harmless synthetic local sources and review declared origin metadata."""
import hashlib,json,subprocess,sys,tempfile
from pathlib import Path
from packreceipt.pip_origin_review import observe

ROOT=Path(__file__).resolve().parents[1]
MODES=('wheel-path','wheel-name','directory','editable','git')
def run():
 with tempfile.TemporaryDirectory(prefix='pip-origin-fixture-') as td:
  root=Path(td);project=root/'project';project.mkdir();wheels=root/'wheels';wheels.mkdir()
  (project/'pyproject.toml').write_text('[build-system]\nrequires=["setuptools"]\nbuild-backend="setuptools.build_meta"\n[project]\nname="receipt-origin-demo"\nversion="1.0.0"\n[tool.setuptools]\npy-modules=["receipt_origin_demo"]\n');(project/'receipt_origin_demo.py').write_text('VALUE="fictional"\n')
  def cmd(*args,cwd=root):
   r=subprocess.run([str(x) for x in args],cwd=cwd,capture_output=True,timeout=45)
   if r.returncode:raise RuntimeError(r.stderr.decode(errors='replace')[-2000:])
   return r.stdout.strip().decode()
  cmd('git','init','-q',cwd=project);cmd('git','add','pyproject.toml','receipt_origin_demo.py',cwd=project);cmd('git','-c','user.name=Fixture','-c','user.email=fixture@example.invalid','commit','-qm','fixture',cwd=project);git=cmd('git','rev-parse','HEAD',cwd=project)
  pip=[sys.executable,'-m','pip'];flags=['--disable-pip-version-check','--no-index','--no-deps','--no-build-isolation'];cmd(*pip,'wheel',*flags,'--wheel-dir',wheels,project);wheel=next(wheels.glob('*.whl'))
  files={};plans={};kinds=[];common={'name':'receipt-origin-demo','version':'1.0.0'}
  expected=[{**common,'kind':'local-archive','url':wheel.as_uri(),'sha256':hashlib.sha256(wheel.read_bytes()).hexdigest()}, {**common,'kind':'unrecorded'}, {**common,'kind':'local-directory','url':project.as_uri()},{**common,'kind':'local-editable','url':project.as_uri()}, {**common,'kind':'local-git','url':project.as_uri(),'commit_id':git}]
  inputs=[[wheel],['--find-links',wheels,'receipt-origin-demo==1.0.0'],[project],['-e',project],['git+'+project.as_uri()]]
  for mode,want,args in zip(MODES,expected,inputs):
   target=root/mode;target.mkdir();cmd(*pip,'install',*flags,'--target',target,*args);dist=next(target.glob('*.dist-info'));got,_,_=observe(dist)
   if got!=want:raise RuntimeError('native origin differs: '+mode)
   files[mode]=dist;plans[mode]=want;kinds.append(got['kind'])
  accepted=[]
  for mode in MODES:
   p=root/(mode+'.json');p.write_text(json.dumps(plans[mode]));pin=hashlib.sha256(p.read_bytes()).hexdigest()
   for other in MODES:
    r=subprocess.run([sys.executable,'-S','-B','-m','packreceipt','pip-origin-review',str(p),str(files[other]),'--require-contract-sha256',pin],cwd=ROOT,capture_output=True,timeout=15)
    if r.returncode!=int(mode!=other):raise RuntimeError((mode,other,r.returncode,r.stderr))
    accepted.append({'expected':mode,'observed':other,'matched':json.loads(r.stdout)['matched']})
  return {'modes':list(MODES),'declared_kinds':kinds,'metadata_name_version_all_same':True,'archive_hash_and_git_commit_matched':True,'checks':len(accepted),'cases':accepted,'network_install':False}
if __name__=='__main__':print(json.dumps(run(),sort_keys=True,indent=2))
