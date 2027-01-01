import argparse,codecs,json,os,subprocess,sys,tempfile,zipfile
from pathlib import Path
from script_metadata_lock_review import review,sha


def study(uv):
    rows=[]
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        env={**os.environ,'UV_CACHE_DIR':str(root/'cache'),'UV_OFFLINE':'1','UV_NO_MANAGED_PYTHON':'1','UV_NO_PROGRESS':'1','UV_NO_CONFIG':'1'}
        wheel=root/'wheel';wheel.mkdir();dist='calibration_probe-1.0.dist-info'
        with zipfile.ZipFile(wheel/'calibration_probe-1.0-py3-none-any.whl','w') as z:
            z.writestr(dist+'/METADATA','Metadata-Version: 2.1\nName: calibration-probe\nVersion: 1.0\nRequires-Python: >=3.10\n')
            z.writestr(dist+'/WHEEL','Wheel-Version: 1.0\nGenerator: local fixture\nRoot-Is-Purelib: true\nTag: py3-none-any\n')
            z.writestr(dist+'/RECORD','')
        for spec in ('>=3.11,<3.13','>=3.10,<3.14'):
          for dependency in ([],['calibration-probe==1.0']):
            for bom in (False,True):
                for prefix in ('','\n','#!/usr/bin/env python\n'):
                    for newline in ('\n','\r\n'):
                        s=prefix+'# /// script\n# requires-python = "'+spec+'"\n# dependencies = '+json.dumps(dependency)+'\n# ///\nprint("local demo, not executed")\n'
                        raw=(codecs.BOM_UTF8 if bom else b'')+s.replace('\n',newline).encode()
                        source=root/f'{len(rows)}.py';source.write_bytes(raw)
                        r=subprocess.run([uv,'lock','--script',str(source),'--python',sys.executable,'--offline','--no-index','--find-links',str(wheel),'--no-progress'],env=env,capture_output=True)
                        assert r.returncode==0,(r.stderr,r.stdout)
                        assert source.read_bytes()==raw
                        lock=Path(str(source)+'.lock').read_bytes();answer=review(raw,lock,sha(raw))
                        rows.append(dict(spec=spec,bom=bom,prefix=prefix,newline=newline,expected=answer['metadata']['clauses'],actual=answer['actual_clauses'],expected_dependencies=answer['metadata']['dependencies'],actual_dependencies=answer['actual_dependencies'],matched=answer['matched']))
    return dict(uv=subprocess.check_output([uv,'--version'],text=True).split()[:2],rows=rows,mismatched=sum(not row['matched'] for row in rows))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('uv');a=p.parse_args();print(json.dumps(study(a.uv),sort_keys=True,separators=(',',':')))
