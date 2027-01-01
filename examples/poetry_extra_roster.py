"""Read-only audit of normalized extra names and simple direct lock membership."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import tomllib

NAME=r"[A-Za-z0-9](?:[A-Za-z0-9_.-]*[A-Za-z0-9])?"
REQUIREMENT=re.compile(rf"({NAME})(?:\s*(?:\(?\s*[<>=!~][0-9A-Za-z*.,<>=!~+_\-\s]*\)?|@\s*file://[^\s;]+))?\Z")


def normalize(name):
    if type(name) is not str or not re.fullmatch(NAME,name) or len(name)>256:
        raise ValueError("ordinary extra or distribution name required")
    return re.sub(r"[-_.]+","-",name).lower()


def names(requirements):
    if type(requirements) is not list or len(requirements)>10000:
        raise ValueError("bounded direct dependency list")
    out=set()
    for item in requirements:
        m=REQUIREMENT.fullmatch(item) if type(item) is str and len(item)<=4096 else None
        if not m:raise ValueError("only simple direct requirement names supported; no markers or nested extras")
        out.add(normalize(m.group(1)))
    return out


def review(source,lock,pin):
    if not 0<len(source)<=2*1024*1024 or not 0<len(lock)<=2*1024*1024:
        raise ValueError("byte budget")
    if hashlib.sha256(source).hexdigest()!=pin:
        raise ValueError("approved source SHA differs")
    project=tomllib.loads(source.decode("utf-8")).get("project")
    if type(project) is not dict or type(project.get("optional-dependencies")) is not dict:
        raise ValueError("explicit project optional-dependencies required")
    if "optional-dependencies" in project.get("dynamic",[]):
        raise ValueError("dynamic optional dependencies unsupported")
    declared=project["optional-dependencies"]
    extra=tomllib.loads(lock.decode("utf-8")).get("extras",{})
    if type(extra) is not dict or len(declared)>1024 or len(extra)>1024:
        raise ValueError("bounded extras tables")
    def collect(table,locked=False):
        groups={}
        for spelling,requirements in table.items():
            name=normalize(spelling)
            if locked:
                if type(requirements) is not list or len(requirements)>10000:raise ValueError("bounded lock member list")
                members={normalize(item) for item in requirements}
                if len(members)!=len(requirements):raise ValueError("duplicate lock member")
            else:
                members=names(requirements)
            row=groups.setdefault(name,{"spellings":[],"members":set()})
            row["spellings"].append(spelling);row["members"].update(members)
        return groups
    a,b=collect(declared),collect(extra,True)
    rows=[]
    for key in sorted(a.keys()|b.keys()):
        empty={"spellings":[],"members":set()}
        x,y=a.get(key,empty),b.get(key,empty)
        missing=sorted(x["members"]-y["members"]);unexpected=sorted(y["members"]-x["members"])
        match=(len(x["spellings"])==len(y["spellings"])==1 and not missing and not unexpected)
        rows.append({"extra":key,"declared_spellings":sorted(x["spellings"]),
                     "locked_spellings":sorted(y["spellings"]),"missing":missing,
                     "unexpected":unexpected,"matched":match})
    return {"matched":all(r["matched"] for r in rows),"extras":rows,
            "source_sha256":pin,"lock_sha256":hashlib.sha256(lock).hexdigest()}


def read(path):
    with Path(path).open("rb") as f:return f.read(2*1024*1024+1)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("project");p.add_argument("lock");p.add_argument("--source-sha256",required=True)
    a=p.parse_args()
    try:result=review(read(a.project),read(a.lock),a.source_sha256)
    except (ValueError,OSError,TypeError,RecursionError):p.exit(2,"extra roster unavailable\n")
    print(json.dumps(result,sort_keys=True))
    return int(not result["matched"])


if __name__=="__main__":
    raise SystemExit(main())
