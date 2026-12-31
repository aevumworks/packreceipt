"""Check semantic numeric-release comparison decisions, independently of the runtime."""
import argparse,hashlib,json,re
from pathlib import Path

OPS=('eq','ne','lt','le','gt','ge')
def release(v):
    if type(v) is not str or not re.fullmatch(r'(?:0|[1-9][0-9]{0,7})(?:\.(?:0|[1-9][0-9]{0,7})){0,7}',v):
        raise ValueError('canonical numeric release only')
    parts=[int(x) for x in v.split('.')]
    while len(parts)>1 and parts[-1]==0:parts.pop()
    return tuple(parts)

def expected(left,right):
    a,b=release(left),release(right)
    return dict(eq=a==b,ne=a!=b,lt=a<b,le=a<=b,gt=a>b,ge=a>=b)

def review(plan,actual):
    if type(plan) is not list or not 1<=len(plan)<=4096 or type(actual) is not list or len(actual)!=len(plan):
        raise ValueError('bounded complete ordered comparisons required')
    ids=set();rows=[]
    for p,a in zip(plan,actual):
        if type(p) is not dict or set(p)!={'id','left','right','representation'} or type(p['id']) is not str or not p['id'] or len(p['id'])>128 or p['id'] in ids or p['representation'] not in ('string','tuple','version'):
            raise ValueError('unique comparison plan')
        ids.add(p['id']);want=expected(p['left'],p['right'])
        if type(a) is not dict or set(a)!={'id',*OPS} or a['id']!=p['id'] or any(type(a[k]) is not bool for k in OPS):
            raise ValueError('ordered boolean decisions')
        diffs=[k for k in OPS if a[k]!=want[k]]
        rows.append(dict(id=p['id'],representation=p['representation'],different=diffs,contradictory_equality=a['eq']==a['ne']))
    return dict(comparisons=len(rows),mismatches=sum(bool(r['different']) for r in rows),contradictions=sum(r['contradictory_equality'] for r in rows),rows=rows,matched=not any(r['different'] for r in rows))

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('plan',type=Path);p.add_argument('actual',type=Path);p.add_argument('--plan-sha256',required=True);a=p.parse_args()
    def read(path):
        with path.open('rb') as f:b=f.read(2*1024*1024+1)
        if len(b)>2*1024*1024:raise ValueError('byte budget')
        return b
    def unique(pairs):
        d={}
        for k,v in pairs:
            if k in d:raise ValueError('duplicate key')
            d[k]=v
        return d
    try:
        raw=read(a.plan)
        if hashlib.sha256(raw).hexdigest()!=a.plan_sha256:raise ValueError('plan pin')
        r=review(json.loads(raw,object_pairs_hook=unique),json.loads(read(a.actual),object_pairs_hook=unique))
    except (ValueError,TypeError,OSError,RecursionError):p.exit(2,'version comparison evidence unavailable\n')
    print(json.dumps(r,sort_keys=True));return int(not r['matched'])
if __name__=='__main__':raise SystemExit(main())
