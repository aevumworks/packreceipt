"""Review explicit PEP 723 Python-version constraints in ordinary local lock files."""
import argparse
import codecs
import hashlib
import json
from pathlib import Path
import re
import tomllib


def sha(data):return hashlib.sha256(data).hexdigest()


def clauses(spec):
    if type(spec) is not str or not spec:
        raise ValueError('explicit version specifier required')
    parts=[p.strip() for p in spec.split(',')]
    # Deliberately compare numeric clauses only, not general PEP 440 semantics.
    if any(not re.fullmatch(r'(?:>=|<=|!=|==|>|<)\s*(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){1,3}',p) for p in parts):
        raise ValueError('unsupported Python version clause')
    return sorted(set(p.replace(' ','').replace('\t','') for p in parts))


def pin(name,spec):
    if type(name) is not str or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]*',name) or type(spec) is not str or not re.fullmatch(r'==[0-9]+(?:\.[0-9]+){0,3}',spec):
        raise ValueError('only simple numeric exact dependency pins supported')
    return [re.sub(r'[-_.]+','-',name).lower(),spec]


def script_metadata(raw):
    if not 0<len(raw)<=2*1024*1024:raise ValueError('source byte budget')
    text=raw.decode('utf-8-sig');lines=text.replace('\r\n','\n').split('\n')
    starts=[i for i,line in enumerate(lines) if line=='# /// script']
    if len(starts)!=1:raise ValueError('expected one script metadata block')
    start=starts[0];block=[]
    for line in lines[start+1:]:
        if line=='# ///':break
        if line=='#':block.append('')
        elif line.startswith('# '):block.append(line[2:])
        else:raise ValueError('invalid script metadata line')
    else:raise ValueError('script metadata terminator missing')
    metadata=tomllib.loads('\n'.join(block))
    requires=clauses(metadata.get('requires-python'))
    deps=metadata.get('dependencies',[])
    if not isinstance(deps,list) or any(type(d) is not str for d in deps):
        raise ValueError('invalid dependencies declaration')
    pins=[]
    for dep in deps:
        name,sep,version=dep.partition('==')
        if not sep:raise ValueError('exact dependency pin required')
        pins.append(pin(name.strip(),'=='+version.strip()))
    if len({p[0] for p in pins})!=len(pins):raise ValueError('duplicate dependency pin')
    return dict(bom=raw.startswith(codecs.BOM_UTF8),metadata_line=start+1,clauses=requires,dependencies=sorted(pins))


def review(source,lock,expected_sha):
    if sha(source)!=expected_sha:raise ValueError('source SHA-256 mismatch')
    expected=script_metadata(source)
    if not 0<len(lock)<=2*1024*1024:raise ValueError('lock byte budget')
    result=tomllib.loads(lock.decode('utf-8'))
    actual=clauses(result.get('requires-python'))
    requirements=result.get('manifest',{}).get('requirements',[])
    if type(requirements) is not list or any(type(r) is not dict or set(r)!={'name','specifier'} for r in requirements):
        raise ValueError('unsupported lock manifest requirements')
    pins=sorted(pin(r['name'],r['specifier']) for r in requirements)
    return dict(source_sha256=expected_sha,lock_sha256=sha(lock),metadata=expected,
                actual_clauses=actual,actual_dependencies=pins,matched=expected['clauses']==actual and expected['dependencies']==pins)


def read(path):
    with Path(path).open('rb') as f:data=f.read(2*1024*1024+1)
    if len(data)>2*1024*1024:raise ValueError('byte budget')
    return data


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('source');p.add_argument('lock');p.add_argument('--source-sha256',required=True);a=p.parse_args()
    try:r=review(read(a.source),read(a.lock),a.source_sha256)
    except (ValueError,TypeError,OSError):p.exit(2,'version evidence unavailable\n')
    print(json.dumps(r,sort_keys=True));return int(not r['matched'])

if __name__=='__main__':raise SystemExit(main())
