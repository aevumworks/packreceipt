"""Bounded exact selected dependency declarations in an admitted wheel."""
from collections import Counter
import hashlib
import io
from pathlib import Path
import zipfile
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
    observed=metadata_from_archive(archive)
    changes={}
    for key in ("requires_dist","provides_extra"):
        want,got=Counter(expected[key]),Counter(observed[key])
        changes[key]={"removed":sorted((want-got).elements()),"added":sorted((got-want).elements())}
    python_match=expected["requires_python"]==observed["requires_python"]
    return {"scope":"wheel_exact_dependency_declarations","matched":expected==observed,"record_matches":True,
            "contract_sha256":digest,"requires_python_matches":python_match,
            "approved_requires_python":expected["requires_python"],"received_requires_python":observed["requires_python"],
            "changes":changes}


def metadata_from_archive(archive):
    names=archive.namelist()
    receipt,=[n for n in names if n.endswith(".dist-info/RECORD")]
    member=receipt.rsplit("/",1)[0]+"/METADATA"
    if [n for n in names if n.endswith(".dist-info/METADATA")]!=[member]:
        raise ValueError("ambiguous METADATA inventory")
    if archive.getinfo(member).file_size>LIMIT:raise ValueError("METADATA byte budget")
    return metadata(archive.read(member))

def compile_contract(approved,out,approved_sha256):
    """Create a new contract from an independently pinned approved wheel."""
    from .wheel_record import review as review_record, MAX_BYTES
    from .wheel_tag_review import review_declarations as review_tags
    if type(approved_sha256) is not str or not re.fullmatch(r"[a-f0-9]{64}",approved_sha256):
        raise ValueError("exact approved wheel SHA-256 required")
    approved=Path(approved);out=Path(out)
    if not approved.is_file():raise ValueError("ordinary approved wheel required")
    with approved.open("rb") as stream:raw=stream.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES or hashlib.sha256(raw).hexdigest()!=approved_sha256:
        raise ValueError("approved wheel byte/pin mismatch")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        record=review_record(archive)
        if not record["matched"] or not review_tags(archive,approved.name,record)["matched"]:
            raise ValueError("approved wheel RECORD/tag evidence did not match")
        selected=metadata_from_archive(archive)
    data=(json.dumps(selected,sort_keys=True,indent=2,ensure_ascii=True)+"\n").encode("ascii")
    if len(data)>LIMIT:raise ValueError("compiled dependency contract budget")
    with out.open("xb") as stream:stream.write(data)
    return {"scope":"wheel_dependency_contract_from_approved_bytes",
            "approved_wheel_sha256":approved_sha256,"contract_sha256":hashlib.sha256(data).hexdigest(),
            "requires_dist_count":len(selected["requires_dist"]),"provides_extra_count":len(selected["provides_extra"])}
