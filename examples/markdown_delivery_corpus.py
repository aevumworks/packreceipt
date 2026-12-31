"""Replay independently pinned own source archives with explicit approved document scope."""
import hashlib,json,sys
from pathlib import Path
from packreceipt.markdown_delivery_review import review,MAX_ARCHIVE

def run(directory,manifest,names=None):
    names=set(names) if names else set(manifest)
    if not names or not names<=set(manifest):raise ValueError('explicit known corpus')
    rows=[]
    for name in sorted(names):
        spec=manifest[name]
        with (directory/(name+'.zip')).open('rb') as f:raw=f.read(MAX_ARCHIVE+1)
        h=hashlib.sha256(raw).hexdigest()
        if len(raw)>MAX_ARCHIVE or h!=spec['archive_sha256']:raise ValueError('corpus archive pin')
        r=review(spec['plan'],raw)
        rows.append(dict(repo=name,commit=spec['commit'],archive_sha256=h,documents=r['selected_documents'],unselected=r['unselected_markdown'],local=r['local_references'],external_unchecked=r['external_or_absolute_unchecked'],fragments_unchecked=r['fragments_unchecked'],findings=r['findings'],matched=r['matched'],result_sha256=hashlib.sha256(json.dumps(r,sort_keys=True,separators=(',',':')).encode()).hexdigest()))
    return dict(repositories=len(rows),documents=sum(r['documents'] for r in rows),local=sum(r['local'] for r in rows),missing=sum(len(r['findings']) for r in rows),all_matched=all(r['matched'] for r in rows),rows=rows)
if __name__=='__main__':
    result=run(Path(sys.argv[1]),json.loads(Path(__file__).with_name('markdown-delivery-corpus.json').read_text(encoding='utf8')),sys.argv[2:])
    print(json.dumps(result,sort_keys=True,indent=2))
    raise SystemExit(int(not result['all_matched']))
