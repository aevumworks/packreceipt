"""Compare a selected distribution's local direct-origin declaration with an approved plan."""
import email.parser
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

from .pip_plan_review import canonical, VERSION, HEX, read


def local_uri(value):
    if not isinstance(value,str) or not 1<=len(value)<=4096 or any(ord(c)<32 for c in value):raise ValueError('local file URI required')
    u=urlsplit(value)
    if u.scheme!='file' or u.netloc not in ('','localhost') or not u.path.startswith('/') or u.query or u.fragment:
        raise ValueError('only local file declarations supported')
    return value


def sha(value):
    if not isinstance(value,str) or not HEX.fullmatch(value):raise ValueError('SHA-256 required')
    return value


def commit(value):
    if not isinstance(value,str) or not re.fullmatch(r'[0-9a-f]{40}|[0-9a-f]{64}',value):raise ValueError('literal Git commit required')
    return value


def contract(p):
    if not isinstance(p,dict):raise ValueError('approved origin plan required')
    kind=p.get('kind')
    fields={'unrecorded':set(),'local-archive':{'url','sha256'},'local-directory':{'url'},'local-editable':{'url'},'local-git':{'url','commit_id'}}
    if kind not in fields or set(p)!={'name','version','kind'}|fields[kind] or canonical(p['name'])!=p['name'] or not isinstance(p['version'],str) or not VERSION.fullmatch(p['version']):raise ValueError('invalid approved origin plan')
    if 'url' in p:local_uri(p['url'])
    if 'sha256' in p:sha(p['sha256'])
    if 'commit_id' in p:commit(p['commit_id'])
    return p


def classify(data):
    if data is None:return {'kind':'unrecorded'}
    if not isinstance(data,dict) or len(data)!=2 or 'url' not in data:raise ValueError('unsupported direct-origin declaration')
    u=local_uri(data['url'])
    if 'archive_info' in data:
        a=data['archive_info']
        if not isinstance(a,dict) or set(a)-{'hash','hashes'} or not isinstance(a.get('hashes'),dict) or set(a['hashes'])!={'sha256'}:raise ValueError('archive digest unavailable')
        h=sha(a['hashes']['sha256'])
        if 'hash' in a and a['hash']!='sha256='+h:raise ValueError('archive digest declarations disagree')
        return {'kind':'local-archive','url':u,'sha256':h}
    if 'dir_info' in data:
        d=data['dir_info'];
        if not isinstance(d,dict) or set(d)-{'editable'} or type(d.get('editable',False)) is not bool:raise ValueError('invalid directory declaration')
        return {'kind':'local-editable' if d.get('editable') else 'local-directory','url':u}
    if 'vcs_info' in data:
        v=data['vcs_info'];
        if not isinstance(v,dict) or set(v)-{'vcs','commit_id','requested_revision'} or v.get('vcs')!='git' or ('requested_revision' in v and not isinstance(v['requested_revision'],str)):
            raise ValueError('unsupported VCS declaration')
        return {'kind':'local-git','url':u,'commit_id':commit(v.get('commit_id'))}
    raise ValueError('unsupported origin kind')


def observe(path):
    path=Path(path)
    if path.is_symlink() or not path.is_dir() or not path.name.endswith('.dist-info'):raise ValueError('select one ordinary dist-info directory')
    meta=path/'METADATA'
    if meta.is_symlink() or not meta.is_file():raise ValueError('missing ordinary package metadata')
    with meta.open('rb') as f:raw=f.read(1024*1024+1)
    if len(raw)>1024*1024:raise ValueError('metadata budget')
    msg=email.parser.BytesParser().parsebytes(raw,headersonly=True)
    names,versions=msg.get_all('Name',[]),msg.get_all('Version',[])
    if len(names)!=1 or len(versions)!=1 or not VERSION.fullmatch(versions[0]):raise ValueError('ambiguous metadata identity')
    origin=path/'direct_url.json'
    if origin.is_symlink():raise ValueError('ordinary declaration required')
    data,digest=read(origin) if origin.exists() else (None,None)
    if digest is not None and data is None:raise ValueError("invalid origin declaration")
    return {'name':canonical(names[0]),'version':versions[0],**classify(data)},hashlib.sha256(raw).hexdigest(),digest


def review(plan_path,dist_info,expected_pin):
    p,digest=read(plan_path)
    if digest!=sha(expected_pin):raise ValueError('approved plan mismatch')
    expected=contract(p);observed,metadata_digest,origin_digest=observe(dist_info)
    changes=sorted(k for k in expected.keys()|observed.keys() if expected.get(k)!=observed.get(k))
    return {'matched':not changes,'expected_kind':expected['kind'],'observed_kind':observed['kind'],'changed_fields':changes,'plan_sha256':digest,'metadata_sha256':metadata_digest,'direct_url_sha256':origin_digest,'declared_metadata_only':True}
