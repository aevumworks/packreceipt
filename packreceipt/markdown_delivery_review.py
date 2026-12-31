"""Read-only local Markdown destination acceptance within a pinned source ZIP."""
import argparse,hashlib,io,json,posixpath,stat
from pathlib import Path
from urllib.parse import urlsplit,unquote
from zipfile import ZipFile,BadZipFile

MAX_ARCHIVE=32*1024*1024
MAX_DOC=2*1024*1024
MAX_DOC_BYTES=16*1024*1024
MAX_MEMBERS=20000

def clean(path):
    return type(path) is str and path and len(path)<=1024 and '\\' not in path and all(p not in ('','.','..') for p in path.split('/'))

def parser():
    from markdown_it import MarkdownIt
    return MarkdownIt('commonmark')

def inventory(z,root):
    prefix=root+'/' if root else ''
    if root and not clean(root):raise ValueError('explicit archive root')
    members=z.infolist()
    if len(members)>MAX_MEMBERS:raise ValueError('archive member budget')
    files={};dirs=set();seen=set()
    for info in members:
        name=info.filename.rstrip('/')
        if not clean(name) or name in seen:raise ValueError('ordinary distinct ZIP members required')
        seen.add(name)
        if not info.filename.startswith(prefix):raise ValueError('member outside declared archive root')
        relative=info.filename[len(prefix):].rstrip('/')
        if not relative:continue
        if stat.S_ISLNK(info.external_attr>>16):raise ValueError('symbolic links not supported')
        if info.is_dir():dirs.add(relative)
        else:files[relative]=info
        parent=relative
        while '/' in parent:
            parent=parent.rsplit('/',1)[0];dirs.add(parent)
    if set(files)&dirs:raise ValueError('ambiguous file/directory namespace')
    return files,dirs

def review(plan,archive,md=None):
    if type(plan) is not dict or set(plan)!={'root','documents'} or type(plan['root']) is not str or type(plan['documents']) is not list or not 1<=len(plan['documents'])<=4096:
        raise ValueError('explicit documentation roster')
    docs=plan['documents']
    if any(not clean(p) or not p.lower().endswith('.md') for p in docs) or len(docs)!=len(set(docs)):raise ValueError('distinct selected Markdown paths required')
    if type(archive) is not bytes or len(archive)>MAX_ARCHIVE:raise ValueError('bounded ZIP')
    if md is None:md=parser()
    with ZipFile(io.BytesIO(archive)) as z:
        files,dirs=inventory(z,plan['root'])
        selected=set(docs)
        unknown_docs=sorted(p for p in files if p.lower().endswith('.md') and p not in selected)
        missing_docs=sorted(p for p in docs if p not in files)
        actual=[p for p in docs if p in files]
        if any(files[p].file_size>MAX_DOC for p in actual) or sum(files[p].file_size for p in actual)>MAX_DOC_BYTES:raise ValueError('selected documentation budget')
        refs=[];external=fragments=0
        for doc in sorted(actual):
            content=z.read(files[doc]).decode('utf8')
            for block in md.parse(content):
                for t in block.children or []:
                    if t.type not in ('link_open','image'):continue
                    href=t.attrGet('href' if t.type=='link_open' else 'src')
                    if not href:continue
                    u=urlsplit(href)
                    if u.scheme or u.netloc or href.startswith('/'):external+=1;continue
                    if u.fragment:fragments+=1
                    if not u.path:continue
                    target=posixpath.normpath(posixpath.join(posixpath.dirname(doc),unquote(u.path)))
                    status=('outside_scope' if target=='..' or target.startswith('../') or target.startswith('/')
                            else 'match' if target=='.' or target in files or target in dirs else 'missing')
                    refs.append(dict(document=doc,line=block.map[0]+1 if block.map else None,href=href,target=target,status=status))
                    if len(refs)>100000:raise ValueError('reference budget')
        return dict(scope='markdown_local_path_only',selected_documents=len(docs),missing_documents=missing_docs,
                    unselected_markdown=unknown_docs,local_references=len(refs),external_or_absolute_unchecked=external,
                    fragments_unchecked=fragments,findings=[r for r in refs if r['status']!='match'],
                    matched=not missing_docs and all(r['status']=='match' for r in refs))

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('plan',type=Path);p.add_argument('archive',type=Path);p.add_argument('--plan-sha256',required=True);p.add_argument('--archive-sha256',required=True);a=p.parse_args()
    def read(path,budget):
        with path.open('rb') as f:b=f.read(budget+1)
        if len(b)>budget:raise ValueError('byte budget')
        return b
    def unique(pairs):
        d={}
        for k,v in pairs:
            if k in d:raise ValueError('duplicate plan key')
            d[k]=v
        return d
    try:
        raw=read(a.plan,2*1024*1024);archive=read(a.archive,MAX_ARCHIVE)
        if hashlib.sha256(raw).hexdigest()!=a.plan_sha256 or hashlib.sha256(archive).hexdigest()!=a.archive_sha256:raise ValueError('pinned inputs required')
        r=review(json.loads(raw,object_pairs_hook=unique),archive)
    except (ValueError,TypeError,OSError,BadZipFile,RecursionError,ImportError,RuntimeError):p.exit(2,'Markdown delivery evidence unavailable (install markdown-it-py for this optional review)\n')
    print(json.dumps(r,sort_keys=True));return int(not r['matched'])
if __name__=='__main__':raise SystemExit(main())
