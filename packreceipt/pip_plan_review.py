"""Review a caller-admitted pip report against independent wheel identities."""
from pathlib import Path
import hashlib
import json
import re
import stat
from itertools import islice
from urllib.parse import unquote, urlsplit

LIMIT=4*1024*1024
HEX=re.compile(r"[a-f0-9]{64}\Z")
NAME=re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9._-]{0,126}[A-Za-z0-9])?\Z")
VERSION=re.compile(r"[A-Za-z0-9][A-Za-z0-9.+!_-]{0,127}\Z")


def canonical(name):
    if not isinstance(name,str) or not NAME.fullmatch(name):raise ValueError("ordinary distribution name required")
    return re.sub(r"[-_.]+","-",name).lower()


def identifier(version,sha):
    if not isinstance(version,str) or not VERSION.fullmatch(version) or not isinstance(sha,str) or not HEX.fullmatch(sha):
        raise ValueError("literal version and SHA-256 required")
    return {"version":version,"sha256":sha}


def read(path):
    path=Path(path)
    if not path.is_file():raise ValueError("ordinary local JSON required")
    with path.open("rb") as f:raw=f.read(LIMIT+1)
    if not raw or len(raw)>LIMIT:raise ValueError("JSON byte budget")
    def unique(pairs):
        result={}
        for key,value in pairs:
            if key in result:raise ValueError("duplicate JSON field")
            result[key]=value
        return result
    return json.loads(raw.decode("utf8"),object_pairs_hook=unique),hashlib.sha256(raw).hexdigest()


def approved_contract(value):
    if type(value) is not dict or not 1<=len(value)<=4096:raise ValueError("nonempty bounded approved distribution roster")
    out={}
    for name,row in value.items():
        if canonical(name)!=name or type(row) is not dict or set(row)!={"version","sha256"}:
            raise ValueError("canonical approved name and exact identity required")
        out[name]=identifier(row["version"],row["sha256"])
    return out


def observed_plan(report):
    if type(report) is not dict or report.get("version")!="1" or type(report.get("install")) is not list:
        raise ValueError("supported pip report version 1 required")
    rows=report["install"]
    if len(rows)>4096:raise ValueError("plan inventory budget")
    out={}
    for row in rows:
        if type(row) is not dict or type(row.get("metadata")) is not dict or type(row.get("download_info")) is not dict:
            raise ValueError("unsupported planned entry")
        name=canonical(row["metadata"].get("name"))
        if name in out:raise ValueError("duplicate normalized planned name")
        info=row["download_info"]
        if set(info)&{"dir_info","vcs_info"} or type(info.get("url")) is not str or len(info["url"])>4096:
            raise ValueError("not an ordinary archive wheel plan")
        url=urlsplit(info["url"])
        if url.scheme not in ("file","https") or not unquote(url.path).endswith(".whl"):
            raise ValueError("only file/HTTPS wheel archive observations supported")
        archive=info.get("archive_info")
        if type(archive) is not dict or type(archive.get("hashes")) is not dict:
            raise ValueError("missing archive SHA-256")
        sha=archive["hashes"].get("sha256")
        if "hash" in archive and archive["hash"]!="sha256="+str(sha):
            raise ValueError("conflicting legacy archive hash")
        out[name]=identifier(row["metadata"].get("version"),sha)
    return out


def wheelhouse_review(expected,folder,planned_filenames=None):
    from .core import scan,is_link
    from .wheel_tag_review import filename_tags
    folder=Path(folder).absolute()
    info=folder.lstat()
    if is_link(info) or not stat.S_ISDIR(info.st_mode) or any(is_link(p.lstat()) for p in folder.parents):
        raise ValueError("ordinary unlinked flat wheelhouse required")
    # Bound flat inventory before hashing; the shared scanner also checks
    # ordinary filesystem changes during its read. No atomic snapshot.
    paths=list(islice(folder.iterdir(),4097))
    if len(paths)>4096:raise ValueError("wheelhouse inventory budget")
    total=0
    for path in paths:
        info=path.lstat()
        if is_link(info) or not stat.S_ISREG(info.st_mode) or not path.name.endswith(".whl"):
            raise ValueError("only ordinary flat wheel files supported")
        total+=info.st_size
        if total>2*1024**3:raise ValueError("wheelhouse byte budget")
    receipt=scan(folder)
    if len(receipt["files"])!=len(paths) or sum(r["size"] for r in receipt["files"])!=total:
        raise ValueError("wheelhouse inventory changed")
    actual={}
    names={}
    duplicates=set()
    for row in receipt["files"]:
        name=row["path"]
        if "/" in name:raise ValueError("flat wheelhouse required")
        filename_tags(name)
        package=name[:-4].rsplit("-",3)[0].split("-")
        if len(package) not in (2,3) or (len(package)==3 and not re.fullmatch(r"[0-9][A-Za-z0-9_]{0,63}",package[2])):
            raise ValueError("ordinary wheel filename identity required")
        dist=canonical(package[0]);value=identifier(package[1],row["sha256"])
        if dist in actual:duplicates.add(dist)
        else:actual[dist]=value;names[dist]=name
    shared=(expected.keys()&actual.keys())-duplicates
    missing=sorted(expected.keys()-actual.keys());extra=sorted(actual.keys()-expected.keys())
    version=sorted(n for n in shared if expected[n]["version"]!=actual[n]["version"])
    digest=sorted(n for n in shared if expected[n]["sha256"]!=actual[n]["sha256"])
    plan_names=planned_filenames or {}
    filename=sorted(n for n in shared if n in plan_names and names[n]!=plan_names[n])
    return {"matched":not(missing or extra or duplicates or version or digest or filename),"file_count":len(receipt["files"]),
            "total_bytes":total,"missing":missing,"unexpected":extra,"duplicate_distributions":sorted(duplicates),
            "version_changed":version,"sha256_changed":digest,"plan_filename_changed":filename}


def review(contract,report,pin=None,wheelhouse=None,*,require_coinstalled_libs=False,max_member_mib=32):
    if require_coinstalled_libs and (wheelhouse is None or not isinstance(pin,str) or not HEX.fullmatch(pin)):
        raise ValueError("library review requires pinned contract and wheelhouse")
    if not require_coinstalled_libs and max_member_mib!=32:raise ValueError("member budget requires library review")
    if type(max_member_mib)!=int or not 32<=max_member_mib<=128:raise ValueError("member budget out of bounds")
    expected,contract_sha=read(contract)
    if pin is not None and pin!=contract_sha:raise ValueError("approved contract pin mismatch")
    recorded,report_sha=read(report)
    a,b=approved_contract(expected),observed_plan(recorded)
    shared=a.keys()&b.keys()
    missing=sorted(a.keys()-b.keys());extra=sorted(b.keys()-a.keys())
    version=sorted(n for n in shared if a[n]["version"]!=b[n]["version"])
    digest=sorted(n for n in shared if a[n]["sha256"]!=b[n]["sha256"])
    result={"scope":"pip_report_planned_wheel_identities","matched":not(missing or extra or version or digest),
            "contract_sha256":contract_sha,"report_sha256":report_sha,"expected_count":len(a),"planned_count":len(b),
            "missing":missing,"unexpected":extra,"version_changed":version,"sha256_changed":digest}
    if wheelhouse is not None:
        planned=result["matched"]
        filenames={canonical(row["metadata"]["name"]):unquote(urlsplit(row["download_info"]["url"]).path).rsplit("/",1)[-1]
                   for row in recorded["install"]}
        downloaded=wheelhouse_review(a,wheelhouse,filenames)
        result.update({"plan_matched":planned,"wheelhouse":downloaded,"matched":planned and downloaded["matched"]})
        if require_coinstalled_libs:
            if not result["matched"]:
                result["library_projection"]={"matched":False,"status":"identity_gate_failed"}
            else:
                from .wheel_set_spread_review import inspect
                # Recheck each approved SHA-256 on the very byte snapshot
                # projected, rather than trusting earlier folder hashing.
                expected={filenames[name]:a[name]["sha256"] for name in a}
                paths=[Path(wheelhouse)/name for name in sorted(expected)]
                projection=inspect(paths,max_member=max_member_mib*1024*1024,expected_sha256=expected)
                result["library_projection"]=projection
                result["matched"]=projection["matched"]
    return result


def compile_requirements(contract,out,pin):
    """Generate exact hash-pinned requirements, without executing pip."""
    if not isinstance(pin,str) or not HEX.fullmatch(pin):raise ValueError("approved contract SHA-256 required")
    data,digest=read(contract)
    if digest!=pin:raise ValueError("approved contract pin mismatch")
    approved=approved_contract(data)
    # Conservative PEP 440-shaped subset. No markers, extras, URLs or
    # resolver options are synthesized; fail closed on unusual versions.
    version_token=re.compile(r"(?:[0-9]+!)?[0-9]+(?:\.[0-9]+)*(?:(?:a|b|rc)[0-9]+)?(?:\.post[0-9]+)?(?:\.dev[0-9]+)?(?:\+[a-z0-9]+(?:\.[a-z0-9]+)*)?\Z")
    if any(not version_token.fullmatch(row["version"]) for row in approved.values()):
        raise ValueError("unsupported pinned requirement version")
    lines=[f'{name}=={approved[name]["version"]} --hash=sha256:{approved[name]["sha256"]}' for name in sorted(approved)]
    raw=("\n".join(lines)+"\n").encode("ascii")
    with Path(out).open("xb") as f:f.write(raw)
    return {"scope":"pip_hash_pinned_requirements_from_approved_contract","contract_sha256":digest,
            "requirements_sha256":hashlib.sha256(raw).hexdigest(),"requirement_count":len(lines)}
