"""Bounded exact selected dependency declarations in an admitted wheel."""
from collections import Counter
import hashlib
import json
import re

LIMIT=128*1024
FIELDS={"requires-python":"requires_python","requires-dist":"requires_dist","provides-extra":"provides_extra"}
KEY=re.compile(rb"[A-Za-z0-9-]{1,64}\Z")


def literal(value):
    if type(value) is not str or not 1<=len(value)<=2048 or not value.isascii() or any(not 32<=ord(c)<=126 for c in value) or value!=value.strip():
        raise ValueError("bounded literal dependency declaration required")
    return value


def normalize(data):
    if type(data) is not dict or set(data)!=set(FIELDS.values()):
        raise ValueError("exact selected dependency fields required")
    if data["requires_python"] is not None:literal(data["requires_python"])
    result={"requires_python":data["requires_python"]}
    for name in ("requires_dist","provides_extra"):
        values=data[name]
        if type(values) is not list or len(values)>512:raise ValueError("dependency declaration inventory")
        result[name]=sorted(literal(v) for v in values)
    return result


def decode_contract(raw,pin=None):
    if not raw or len(raw)>LIMIT:raise ValueError("dependency contract byte budget")
    digest=hashlib.sha256(raw).hexdigest()
    if pin is not None and pin!=digest:raise ValueError("dependency contract pin mismatch")
    def unique(pairs):
        out={}
        for key,value in pairs:
            if key in out:raise ValueError("duplicate dependency contract field")
            out[key]=value
        return out
    return normalize(json.loads(raw.decode("utf8"),object_pairs_hook=unique)),digest


def metadata(raw):
    if not raw or len(raw)>LIMIT:raise ValueError("METADATA byte budget")
    selected={k:[] for k in FIELDS.values()}
    prior=None
    for line in raw.split(b"\n"):
        if line.endswith(b"\r"):line=line[:-1]
        if not line:break
        if b"\r" in line or b"\0" in line:raise ValueError("unsupported METADATA newline/control")
        if line.startswith((b" ",b"\t")):
            if prior is None or prior in FIELDS:raise ValueError("folded selected dependency header")
            continue
        name,sep,value=line.partition(b":")
        if not sep or not KEY.fullmatch(name):raise ValueError("unsupported METADATA field")
        prior=name.decode("ascii").lower()
        if prior in FIELDS:
            selected[FIELDS[prior]].append(literal(value.strip(b" \t").decode("ascii")))
    python=selected["requires_python"]
    if len(python)>1:raise ValueError("ambiguous Requires-Python")
    selected["requires_python"]=python[0] if python else None
    return normalize(selected)


def review_declarations(archive,expected,digest,record):
    if not record["matched"]:
        return {"scope":"wheel_exact_dependency_declarations","matched":False,"record_matches":False,"contract_sha256":digest}
    names=archive.namelist()
    receipt,=[n for n in names if n.endswith(".dist-info/RECORD")]
    member=receipt.rsplit("/",1)[0]+"/METADATA"
    if [n for n in names if n.endswith(".dist-info/METADATA")]!=[member]:
        raise ValueError("ambiguous METADATA inventory")
    if archive.getinfo(member).file_size>LIMIT:raise ValueError("METADATA byte budget")
    observed=metadata(archive.read(member))
    changes={}
    for key in ("requires_dist","provides_extra"):
        want,got=Counter(expected[key]),Counter(observed[key])
        changes[key]={"removed":sorted((want-got).elements()),"added":sorted((got-want).elements())}
    python_match=expected["requires_python"]==observed["requires_python"]
    return {"scope":"wheel_exact_dependency_declarations","matched":expected==observed,"record_matches":True,
            "contract_sha256":digest,"requires_python_matches":python_match,
            "approved_requires_python":expected["requires_python"],"received_requires_python":observed["requires_python"],
            "changes":changes}
