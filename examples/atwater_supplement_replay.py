from pathlib import Path
from tempfile import TemporaryDirectory
import argparse, hashlib, json, shutil, subprocess
from packreceipt.core import scan
from examples.supplement_receipt import audit
parser = argparse.ArgumentParser(description='Replay a pinned public six-sheet addendum locally')
parser.add_argument('memo', type=Path)
parser.add_argument('revised', type=Path)
args = parser.parse_args()
memo, revised = args.memo.resolve(), args.revised.resolve()
ids=[9,10,11,13,14,15]
digest=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def save(p,v):p.write_text(json.dumps(v),encoding='utf-8')
if digest(memo) != 'dea0dcdb4979ec774b242d01bfa19faa949ee65d9474ff64f665023a1d2bc384' or digest(revised) != '93bc761d82b0faf0568d8373d99879d8d996ab8335413aa4bde4b35279662816':
    raise SystemExit('Pinned public source hashes do not match; no replay.')
with TemporaryDirectory() as td:
 p=Path(td);first=p/'first';sup=p/'supplement';first.mkdir();sup.mkdir()
 shutil.copyfile(memo,first/'memo.pdf')
 receipt=p/'first.json';approved=p/'expected.json';observed=p/'observed.json'
 save(receipt,scan(first))
 scope=dict(scope='Atwater-local-replay-drawings-only',first_receipt_sha256=digest(receipt))
 ref=p/'reference';ref.mkdir()
 subprocess.run(['pdfseparate','-f','9','-l','15',str(revised),str(ref/'sheet-%d.pdf')],check=True)
 # Independent hand-selected sheet IDs from memo, visually checked PDF title numbers.
 save(approved,{**scope,'rows':[dict(id=str(i),revision='published-2024-08-09',sha256=digest(ref/f'sheet-{i}.pdf')) for i in ids]})
 for i in ids:shutil.copyfile(ref/f'sheet-{i}.pdf',sup/f'sheet-{i}.pdf')
 rows=[dict(id=str(i),revision='published-2024-08-09',path=f'sheet-{i}.pdf') for i in ids]
 def run(name,rr=rows):
  save(observed,{**scope,'rows':rr})
  r=audit(receipt,first,approved,observed,sup)
  assert r['approved_rows']==r['observed_rows']==r['supplement_files']==6
  print(name,json.dumps(r))
  return r
 assert run('correct')['matches']
 # Same file count, wrong membership; observed identity follows title, not filename.
 shutil.copyfile(ref/'sheet-12.pdf',sup/'sheet-14.pdf')
 r=run('wrong membership',[{**x,'id':'12'} if x['id']=='14' else x for x in rows])
 assert r['missing_ids']==['14'] and r['unexpected_ids']==['12'] and not r['matches']
 r=run('mislabelled bytes')
 assert r['wrong_bytes_ids']==['14'] and not r['matches']
 shutil.copyfile(ref/'sheet-14.pdf',sup/'sheet-14.pdf')
 # Local simulated frozen-reference change only; downloaded originals untouched.
 shutil.copyfile(ref/'sheet-12.pdf',first/'memo.pdf')
 r=run('reference altered')
 assert not r['first_matches'] and not r['matches'] and not r['wrong_bytes_ids']
 shutil.copyfile(memo,first/'memo.pdf')
 assert run('restored')['matches']
