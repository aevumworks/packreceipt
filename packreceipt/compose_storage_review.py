"""Compare pinned, trusted Docker Compose rendered JSON storage declarations."""
import hashlib
import json
from pathlib import Path, PurePosixPath

from .uv_runtime_review import decode, LIMIT


def obj(value):
    if type(value) is not dict:
        raise ValueError("object expected")
    return value


def string(value):
    if type(value) is not str or not value or "\0" in value:
        raise ValueError("nonempty string required")
    return value


def boolean(value):
    if type(value) is not bool:
        raise ValueError("boolean required")
    return value


def absolute(value):
    value=string(value)
    if not PurePosixPath(value).is_absolute() or value.startswith("//"):
        raise ValueError("canonical Linux absolute path required")
    return value


def storage(raw):
    data=decode(raw)
    services=obj(data.get("services"))
    volumes=obj(data.get("volumes",{}))
    if len(services)>8192 or len(volumes)>8192:
        raise ValueError("bounded service roster required")
    mounts={}
    for service, definition in services.items():
        string(service)
        rows=obj(definition).get("volumes",[])
        if type(rows) is not list:
            raise ValueError("rendered volumes list required")
        for mount in rows:
            mount=obj(mount)
            target=absolute(mount.get("target"))
            source=string(mount.get("source"))
            kind=mount.get("type")
            key=(service,target)
            if key in mounts or len(mounts)>=16384:
                raise ValueError("ambiguous or excessive mount roster")
            read_only=boolean(mount.get("read_only",False))
            if kind=="bind":
                effective=absolute(source)
                subpath=None
                policy=None
            elif kind=="volume":
                definition=obj(volumes.get(source))
                effective=string(definition.get("name"))
                opts=obj(definition.get("driver_opts",{}))
                if any(type(v) is not str for v in opts.values()):
                    raise ValueError("rendered driver options required")
                driver=definition.get("driver")
                if driver is not None:string(driver)
                subpath=obj(mount.get("volume",{})).get("subpath")
                if subpath is not None:string(subpath)
                policy=(driver,tuple(sorted(opts.items())),boolean(definition.get("external",False)),
                        boolean(obj(mount.get("volume",{})).get("nocopy",False)))
            else:
                raise ValueError("only named volume and bind mounts supported")
            mounts[key]=(kind,effective,subpath,read_only,policy)
    return mounts


def review(approved,received,pin):
    if hashlib.sha256(approved).hexdigest()!=pin:
        raise ValueError("approved config digest mismatch")
    a,b=storage(approved),storage(received)
    if not a:
        raise ValueError("approved storage roster empty")
    common=a.keys() & b.keys()
    diff={
        "missing_mounts":len(a.keys()-b.keys()),
        "added_mounts":len(b.keys()-a.keys()),
        "endpoint_changes":sum(a[k][:3]!=b[k][:3] for k in common),
        "read_only_changes":sum(a[k][3]!=b[k][3] for k in common),
        "volume_policy_changes":sum(a[k][4]!=b[k][4] for k in common),
    }
    status="mismatch" if any(diff.values()) else "match"
    return {"status":status,"matches":status=="match","exit_code":int(status!="match"),
            "approved_mounts":len(a),"received_mounts":len(b),**diff,
            "scope":"saved resolved Linux mount declarations only; not live data, volume existence, mount permissions or backup validation"}


def bounded(path):
    with Path(path).open("rb") as f:return f.read(LIMIT+1)


def add_arguments(p):
    p.add_argument("approved",type=Path)
    p.add_argument("received",type=Path)
    p.add_argument("--require-approved-sha256",required=True)
    return p


def run(a):
    try:r=review(bounded(a.approved),bounded(a.received),a.require_approved_sha256)
    except (OSError,ValueError,TypeError,KeyError,RecursionError,OverflowError):
        r={"status":"unavailable","matches":False,"exit_code":2}
    print(json.dumps(r,sort_keys=True))
    return r["exit_code"]


if __name__=="__main__":
    import argparse
    raise SystemExit(run(add_arguments(argparse.ArgumentParser(description=__doc__)).parse_args()))
