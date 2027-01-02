"""Select an explicit stable Python download candidate from a pinned offline uv catalog."""
import argparse
import hashlib
import json
import re
from pathlib import Path
from urllib.parse import urlsplit

LIMIT=4*1024*1024
VERSION=re.compile(r"([0-9]+)\.([0-9]+)\.([0-9]+)(?:(a|b|rc)([0-9]+))?\Z")
ATOM=re.compile(r"[a-z0-9_]+\Z")
FIELDS=("implementation","variant","os","arch","libc")


def unique(pairs):
    out={}
    for k,v in pairs:
        if k in out:raise ValueError("duplicate JSON member")
        out[k]=v
    return out


def read(path):
    with Path(path).open("rb") as f: raw=f.read(LIMIT+1)
    if len(raw)>LIMIT:raise ValueError("file too large")
    return raw


def validate_policy(policy):
    if not isinstance(policy,dict) or set(policy)!={*FIELDS,"version_prefix"}:
        raise ValueError("explicit implementation, variant, target and version prefix required")
    if any(not isinstance(policy[k],str) or not ATOM.fullmatch(policy[k]) for k in FIELDS):
        raise ValueError("invalid target field")
    prefix=policy["version_prefix"]
    if not isinstance(prefix,list) or not 1<=len(prefix)<=3 or any(type(x) is not int or not 0<=x<10000 for x in prefix):
        raise ValueError("invalid numeric prefix")
    return tuple(prefix)


def candidate(catalog,policy):
    prefix=validate_policy(policy)
    if not isinstance(catalog,list) or len(catalog)>10000:raise ValueError("bounded catalog list required")
    seen=set();eligible=[];prerelease=0
    for row in catalog:
        if not isinstance(row,dict) or not all(k in row for k in (*FIELDS,"key","version","version_parts","url","path","symlink")):
            raise ValueError("missing catalog fields")
        if any(not isinstance(row[k],str) or not ATOM.fullmatch(row[k]) for k in FIELDS):
            raise ValueError("invalid catalog target")
        m=VERSION.fullmatch(row["version"]) if isinstance(row["version"],str) else None
        if m is None:raise ValueError("unsupported catalog version")
        version=tuple(map(int,m.group(1,2,3)))
        parts=row["version_parts"]
        if not isinstance(parts,dict) or set(parts)!={"major","minor","patch"} or any(type(parts[k]) is not int for k in parts) or tuple(parts[k] for k in ("major","minor","patch"))!=version:
            raise ValueError("version declaration differs")
        variant="" if row["variant"]=="default" else "+"+row["variant"]
        expected_key=f"{row['implementation']}-{row['version']}{variant}-{row['os']}-{row['arch']}-{row['libc']}"
        if row["key"]!=expected_key or row["key"] in seen:
            raise ValueError("duplicate or inconsistent candidate key")
        seen.add(row["key"])
        if row["path"] is not None or row["symlink"] is not None or not isinstance(row["url"],str):
            raise ValueError("download-only catalog required")
        u=urlsplit(row["url"])
        if u.scheme!="https" or not u.netloc or u.username or u.password:
            raise ValueError("expected ordinary HTTPS candidate URL")
        if any(row[k]!=policy[k] for k in FIELDS) or version[:len(prefix)]!=prefix:continue
        if m[4]:prerelease+=1;continue
        eligible.append((version,{"key":row["key"],"version":row["version"],"url":row["url"]}))
    eligible.sort(key=lambda x:x[0],reverse=True)
    if len(eligible)>1 and eligible[0][0]==eligible[1][0]:raise ValueError("ambiguous highest stable version")
    return {"status":"selected" if eligible else "no_stable_match","selected":eligible[0][1] if eligible else None,
            "eligible_stable":len(eligible),"excluded_prerelease":prerelease,
            "scope":"explicit policy on captured catalog; not installer prediction or installation"}


def review_path(catalog,policy,pin,expected_key=None,expected_url=None):
    raw=read(catalog);actual_pin=hashlib.sha256(raw).hexdigest()
    if actual_pin!=pin:raise ValueError("catalog pin")
    if (expected_key is None)!=(expected_url is None):raise ValueError("expected key and URL must be supplied together")
    result=candidate(json.loads(raw,object_pairs_hook=unique),json.loads(read(policy),object_pairs_hook=unique))
    selected=result["selected"]
    if expected_key is not None:
        result["approved_selection_matches"]=bool(selected and selected["key"]==expected_key and selected["url"]==expected_url)
    return {"catalog_sha256":actual_pin,**result}

def exit_code(result):
    return int(result["status"]!="selected" or result.get("approved_selection_matches") is False)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("catalog");p.add_argument("policy");p.add_argument("--require-catalog-sha256",required=True);p.add_argument("--expect-key");p.add_argument("--expect-url");a=p.parse_args()
    try:
        result=review_path(a.catalog,a.policy,a.require_catalog_sha256,a.expect_key,a.expect_url)
    except (OSError,ValueError,TypeError,OverflowError):
        print(json.dumps({"status":"unavailable"}));return 2
    print(json.dumps(result,sort_keys=True));return exit_code(result)

if __name__=="__main__":raise SystemExit(main())
