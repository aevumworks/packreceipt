"""Review a caller-admitted pip report against independent wheel identities."""
from pathlib import Path
import hashlib
import json
import re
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


def review(contract,report,pin=None):
    expected,contract_sha=read(contract)
    if pin is not None and pin!=contract_sha:raise ValueError("approved contract pin mismatch")
    recorded,report_sha=read(report)
    a,b=approved_contract(expected),observed_plan(recorded)
    shared=a.keys()&b.keys()
    missing=sorted(a.keys()-b.keys());extra=sorted(b.keys()-a.keys())
    version=sorted(n for n in shared if a[n]["version"]!=b[n]["version"])
    digest=sorted(n for n in shared if a[n]["sha256"]!=b[n]["sha256"])
    return {"scope":"pip_report_planned_wheel_identities","matched":not(missing or extra or version or digest),
            "contract_sha256":contract_sha,"report_sha256":report_sha,"expected_count":len(a),"planned_count":len(b),
            "missing":missing,"unexpected":extra,"version_changed":version,"sha256_changed":digest}
