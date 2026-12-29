"""Review uv's restricted exact-pinned, one-hash-per-wheel compile output."""
import re,hashlib
from pathlib import Path
from .pip_plan_review import approved_contract,canonical,identifier,read,LIMIT
HEAD=re.compile(r'([A-Za-z0-9_.-]+)==([A-Za-z0-9.+!_-]+) \\\Z')
HASH=re.compile(r'[ \t]+--hash=sha256:([0-9a-f]{64})\Z')


def observed_lock(raw):
    if type(raw) is not bytes or not 1<=len(raw)<=LIMIT:raise ValueError('bounded lock bytes')
    text=raw.decode('ascii').replace('\r\n','\n')
    if '\r' in text or any(ord(c)<32 and c not in '\n\t' for c in text):raise ValueError('ordinary lock text')
    lines=text.splitlines();out={}
    if not lines or len(lines)%2 or len(lines)>8192:raise ValueError('explicit exact pin and one SHA-256 per package')
    for h,b in zip(lines[::2],lines[1::2]):
        m=HEAD.fullmatch(h);n=HASH.fullmatch(b)
        if m is None or n is None:raise ValueError('unsupported lock syntax')
        name=canonical(m[1])
        if name in out:raise ValueError('duplicate normalized package')
        out[name]=identifier(m[2],n[1])
    return out


def review(contract,lock,pin):
    plan,digest=read(contract)
    if digest!=pin:raise ValueError('approved roster digest')
    wanted=approved_contract(plan);observed=observed_lock(lock);common=wanted.keys()&observed.keys()
    return {'matched':wanted==observed,'approved_sha256':digest,'observed_sha256':hashlib.sha256(lock).hexdigest(),'missing':sorted(wanted.keys()-observed.keys()),'unexpected':sorted(observed.keys()-wanted.keys()),'version_changed':sorted(n for n in common if wanted[n]['version']!=observed[n]['version']),'sha256_changed':sorted(n for n in common if wanted[n]['sha256']!=observed[n]['sha256'])}


def review_path(contract,lock,pin):
    with Path(lock).open("rb") as f:return review(contract,f.read(LIMIT+1),pin)


def main():
    import argparse,json
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('approved',type=Path);p.add_argument('lock',type=Path);p.add_argument('--require-contract-sha256',required=True);a=p.parse_args()
    try:
        with a.lock.open('rb') as f:result=review(a.approved,f.read(LIMIT+1),a.require_contract_sha256)
    except (OSError,ValueError,RecursionError,OverflowError):p.exit(2,'exact uv lock evidence unavailable\n')
    print(json.dumps(result,sort_keys=True));return int(not result['matched'])
if __name__=='__main__':raise SystemExit(main())
