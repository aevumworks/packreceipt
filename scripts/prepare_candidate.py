"""Prepare and independently verify a local PackReceipt development candidate.

No upload, release creation, tag, or version change. Trusted quiet checkout
only. A successful receipt records evidence, never publication approval.
"""
import argparse,hashlib,json,os,platform,subprocess,sys
from importlib.metadata import version as distribution_version
from pathlib import Path
from build_release import ROOT,VERSION,release_files
from build_wheel import wheel_timestamp

MAX_SOURCE_BYTES=64*1024*1024
EXPECTED_CHECKS={'source_bundle','zipapp','wheel_package','wheel_record','wheel_console_scripts','wheel_compatibility','wheel_dependencies','wheel_identity'}

def sha(raw):return hashlib.sha256(raw).hexdigest()

def snapshot():
    items={};total=0
    for p in release_files():
        with p.open('rb') as f:b=f.read(MAX_SOURCE_BYTES-total+1)
        total+=len(b)
        if total>MAX_SOURCE_BYTES:raise ValueError('declared source byte budget')
        items[p.relative_to(ROOT).as_posix()]=b
    return items

def source_digest(items):
    rows=[dict(path=k,bytes=len(v),sha256=sha(v)) for k,v in sorted(items.items())]
    return sha(json.dumps(rows,sort_keys=True,separators=(',',':')).encode())

def stage(items,dest,mtime):
    dest.mkdir()
    for name,b in items.items():
        p=dest/name;p.parent.mkdir(parents=True,exist_ok=True)
        with p.open('xb') as f:f.write(b)
        os.utime(p,(mtime,mtime))

def checked(args,cwd,log,env=None):
    r=subprocess.run([str(x) for x in args],cwd=cwd,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=180)
    with log.open('xb') as f:f.write(r.stdout)
    if r.returncode:raise ValueError(f'{log.name}: exit {r.returncode}')
    return r.stdout

def artifacts(attempt):
    expected={'dist':{f'packreceipt-{VERSION}.pyz',f'packreceipt-{VERSION}.zip','SHA256SUMS.txt'},
              'wheel':{f'packreceipt-{VERSION}-py3-none-any.whl'}}
    paths={}
    for directory,names in expected.items():
        actual={p.name:p for p in (attempt/directory).iterdir()}
        if set(actual)!=names or any(not p.is_file() or p.is_symlink() for p in actual.values()):
            raise ValueError('candidate artifact roster differs')
        paths.update(actual)
    return {name:dict(bytes=p.stat().st_size,sha256=sha(p.read_bytes())) for name,p in sorted(paths.items())}

def validate_receipt(report):
    if type(report) is not dict or report.get('matched') is not True or report.get('source_version')!=VERSION or set(report.get('checks',{}))!=EXPECTED_CHECKS:
        raise ValueError('incomplete release-set acceptance')
    if any(not isinstance(v,dict) or v.get('matched') is not True for v in report['checks'].values()):
        raise ValueError('release-set check differs')

def prepare(out,epoch,expected_source=None):
    wheel_timestamp(epoch)
    items=snapshot();digest=source_digest(items)
    if expected_source is not None and digest!=expected_source:raise ValueError('approved source digest differs')
    out=Path(out).absolute()
    out.mkdir(exist_ok=False)
    result={}
    for index,name in enumerate(('a','b')):
        attempt=out/name;attempt.mkdir()
        src=attempt/'source';stage(items,src,1700000100+index*1000)
        wheel=attempt/'wheel';wheel.mkdir()
        env=os.environ|{'PIP_NO_INDEX':'1','PIP_DISABLE_PIP_VERSION_CHECK':'1','PYTHONPATH':str(src)}
        checked([sys.executable,'-B',src/'scripts/build_release.py','--out-dir',attempt/'dist'],src,attempt/'build-release.log',env)
        checked([sys.executable,'-B',src/'scripts/build_wheel.py','--out-dir',wheel,'--source-date-epoch',epoch],src,attempt/'build-wheel.log',env)
        app=attempt/'dist'/f'packreceipt-{VERSION}.pyz';bundle=attempt/'dist'/f'packreceipt-{VERSION}.zip';whl=wheel/f'packreceipt-{VERSION}-py3-none-any.whl'
        raw=checked([sys.executable,'-B',src/'scripts/release_set_review.py','--zipapp',app,'--bundle',bundle,'--wheel',whl],src,attempt/'release-receipt.json',env)
        report=json.loads(raw);validate_receipt(report)
        result[name]=dict(artifacts=artifacts(attempt),release_receipt_sha256=sha(raw),checks=sorted(report['checks']))
    if result['a']!=result['b']:raise ValueError('independent build evidence differs')
    runenv=os.environ.copy();runenv.pop('PYTHONPATH',None);runenv.update(PIP_NO_INDEX='1',PIP_DISABLE_PIP_VERSION_CHECK='1')
    venv=out/'venv'
    checked([sys.executable,'-m','venv',venv],out,out/'venv.log',runenv)
    python=venv/('Scripts/python.exe' if os.name=='nt' else 'bin/python')
    console=venv/('Scripts/packreceipt.exe' if os.name=='nt' else 'bin/packreceipt')
    wheel=out/'a/wheel'/f'packreceipt-{VERSION}-py3-none-any.whl'
    app=out/'a/dist'/f'packreceipt-{VERSION}.pyz'
    checked([python,'-m','pip','install','--no-index','--no-deps',wheel],out,out/'install.log',runenv)
    empty=out/'empty';empty.mkdir()
    smoke=checked([python,'-I',out/'a/source/scripts/installed_smoke.py'],empty,out/'installed-smoke.log',runenv)
    portable=checked([sys.executable,'-I',app,'demo'],empty,out/'portable-demo.json',runenv)
    installed=checked([console,'demo'],empty,out/'installed-demo.json',runenv)
    if portable!=installed or list(empty.iterdir()):raise ValueError('installed and portable demo differ or wrote into cwd')
    demo=json.loads(portable)
    if demo.get('demo_ok') is not True or demo.get('sender_unchanged') is not True or [c['exit'] for c in demo.get('cases',[])]!=[0,1,1]:
        raise ValueError('demo verdict differs')
    if source_digest(snapshot())!=digest:raise ValueError('declared source changed during candidate preparation')
    receipt=dict(status='verified_local_candidate',published=False,source_version=VERSION,source_sha256=digest,
                 source_files=len(items),source_date_epoch=epoch,toolchain=dict(python=platform.python_version(),system=platform.system(),machine=platform.machine(),pip=distribution_version('pip'),setuptools=distribution_version('setuptools'),wheel=distribution_version('wheel')),
                 attempts=result,installed_smoke_sha256=sha(smoke),portable_demo_sha256=sha(portable),installed_demo_sha256=sha(installed),demo_exits=[0,1,1])
    with (out/'candidate-receipt.json').open('x',encoding='utf8') as f:json.dump(receipt,f,sort_keys=True,indent=2);f.write('\n')
    return receipt

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out-dir',type=Path,required=True);p.add_argument('--source-date-epoch',type=int,required=True);p.add_argument('--expected-source-sha256');a=p.parse_args()
    try:r=prepare(a.out_dir,a.source_date_epoch,a.expected_source_sha256)
    except (ValueError,OSError,subprocess.SubprocessError,TypeError,KeyError):p.exit(2,'Candidate preparation unavailable; inspect the new attempt directory if created.\n')
    print(json.dumps(r,sort_keys=True));return 0
if __name__=='__main__':raise SystemExit(main())
