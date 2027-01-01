"""Plan exact versioned zipapp destinations and check the received entrypoint bytes."""
import argparse,hashlib,json,re,stat,unicodedata
from collections import defaultdict
from pathlib import Path,PurePath
from zipfile import ZipFile,BadZipFile

def parse(rows):
    if type(rows) is not list or not 1<=len(rows)<=1000:raise ValueError("bounded approved roster")
    approved={}
    portable=set()
    for row in rows:
        if type(row) is not dict or set(row)!={"name","main_sha256"}:raise ValueError("name and entrypoint digest")
        name=row["name"];digest=row["main_sha256"]
        if type(name) is not str or not 1<=len(name.encode("utf-8"))<=200 or name in (".","..") or any(ch in name for ch in '/\\:\0') or name.endswith((".", " ")) or any(ord(ch)<32 for ch in name):
            raise ValueError("ordinary versioned basename required")
        if type(digest) is not str or not re.fullmatch(r"[0-9a-f]{64}",digest):raise ValueError("entrypoint pin")
        target=name+".pyz"
        normalized=unicodedata.normalize("NFC",target).casefold()
        if normalized in portable:raise ValueError("ambiguous output name")
        portable.add(normalized);approved[target]=digest
    return approved

def mapping(rows):
    approved=parse(rows);groups=defaultdict(list)
    for row in rows:
        name=row["name"]
        # The tested native CPython 3.12/3.13 default uses with_suffix.
        groups[PurePath(name).with_suffix(".pyz").name].append(name+".pyz")
    return {"expected_targets":list(approved),"native_default_collisions":{k:v for k,v in groups.items() if len(v)>1},
            "native_default_name_changes":sum(k!=n for k,vs in groups.items() for n in vs)}

def review(rows,directory):
    approved=parse(rows);out=[]
    for target,pin in approved.items():
        candidate=directory/target
        try:
            s=candidate.lstat()
            if not stat.S_ISREG(s.st_mode) or s.st_size>64*1024*1024:raise ValueError("ordinary bounded archive")
            with ZipFile(candidate) as z:
                members=z.infolist()
                if len(members)>10000:raise ValueError("archive member bound")
                matches=[m for m in members if m.filename=="__main__.py"]
                if len(matches)!=1 or matches[0].file_size>1024*1024:raise ValueError("one bounded entrypoint")
                with z.open(matches[0]) as f:raw=f.read(1024*1024+1)
                if len(raw)>1024*1024:raise ValueError("entrypoint extent")
                actual=hashlib.sha256(raw).hexdigest()
                out.append({"target":target,"status":"match" if actual==pin else "differs","actual_main_sha256":actual})
        except FileNotFoundError:out.append({"target":target,"status":"missing"})
        except (OSError,ValueError,BadZipFile,RuntimeError,NotImplementedError):out.append({"target":target,"status":"unverified"})
    return {**mapping(rows),"results":out,"matched":all(r["status"]=="match" for r in out)}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("approved",type=Path);p.add_argument("received",type=Path,nargs="?")
    p.add_argument("--require-plan-sha256",required=True);a=p.parse_intermixed_args()
    try:
        with a.approved.open("rb") as f:raw=f.read(1024*1024+1)
        if len(raw)>1024*1024 or hashlib.sha256(raw).hexdigest()!=a.require_plan_sha256:raise ValueError("plan digest")
        rows=json.loads(raw)
        receipt=mapping(rows) if a.received is None else review(rows,a.received)
    except (OSError,ValueError,TypeError,RecursionError):return 2
    print(json.dumps(receipt,ensure_ascii=True,sort_keys=True))
    if a.received is None:return 0
    if any(r["status"]=="unverified" for r in receipt["results"]):return 2
    return int(not receipt["matched"])
if __name__=="__main__":raise SystemExit(main())
