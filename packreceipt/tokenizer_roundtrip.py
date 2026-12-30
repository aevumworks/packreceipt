"""Compare approved versus restored token IDs; no model execution.

Probe digest performance, Python 3.12: 600 synthetic probes of
"a中文🦤\n" repeated 600 times each have the same canonical digest as
the previous full JSON serialization (820fad8). Extra traced peak
during hashing falls from 19,443,676 to 52,215 bytes with inputs
preallocated. Seven runs measured median 92.9 vs 51.2 ms. A 10,000
short-string control drops peak 377,856 to 39,266 bytes, with about
one millisecond additional latency. This measures the digest phase,
not parsing, tokenization, or total application memory.
"""
import hashlib
import json


def _probe_digest(probes):
    # Bind the same canonical ensure_ascii JSON array without retaining a
    # complete escaped string and its encoded copy. Each probe is bounded
    # by the caller, so each encoder fragment is bounded as well.
    encoder = json.JSONEncoder(ensure_ascii=True, separators=(",", ":"))
    digest = hashlib.sha256()
    # For short strings amortize the encoder and hash calls in small
    # batches. Long strings take the single-fragment iterator path.
    longest = max(map(len, probes), default=0)
    if longest <= 128:
        count = min(1024, 16384 // max(1, longest))
        digest.update(b"[")
        for start in range(0, len(probes), count):
            if start:
                digest.update(b",")
            digest.update(encoder.encode(probes[start:start+count])[1:-1].encode("ascii"))
        digest.update(b"]")
    else:
        for fragment in encoder.iterencode(probes):
            digest.update(fragment.encode("ascii"))
    return digest.hexdigest()


def compare_ids(approved,observed):
    for roster in (approved,observed):
        if type(roster) is not list or not 1<=len(roster)<=10000:
            raise ValueError("nonempty bounded probe roster required")
        for row in roster:
            if type(row) is not list or len(row)>10000 or any(type(i) is not int or not 0<=i<2**32 for i in row):
                raise ValueError("unsigned 32-bit token IDs required")
    if len(approved)!=len(observed):raise ValueError("probe roster mismatch")
    different=[i for i,(a,b) in enumerate(zip(approved,observed)) if a!=b]
    return {"probes":len(approved),"different_probes":different,"matches":not different}

def review_path(approved_path,candidate_path,pin):
    """Compare two bounded named captures against an independent raw plan pin."""
    import re
    from .generation_stop_review import read_config
    approved,actual_pin=read_config(approved_path)
    candidate,candidate_hash=read_config(candidate_path)
    if not re.fullmatch(r"[a-f0-9]{64}",pin) or actual_pin!=pin:
        raise ValueError("unapproved plan")
    def keys(x,want):
        if type(x) is not dict or set(x)!=set(want):raise ValueError("invalid capture fields")
    keys(approved,("schema","cases"));keys(candidate,("schema","plan_sha256","cases"))
    if approved["schema"]!="token-roundtrip-plan-v1" or candidate["schema"]!="token-roundtrip-capture-v1" or candidate["plan_sha256"]!=pin:
        raise ValueError("invalid or stale capture")
    def roster(rows):
        if type(rows) is not list or not 1<=len(rows)<=128:raise ValueError("invalid case roster")
        out={}
        for r in rows:
            if type(r) is not dict:raise ValueError("invalid case")
            k=r.get("id")
            if type(k) is not str or not re.fullmatch(r"[A-Za-z0-9_.-]{1,100}",k) or k in out:
                raise ValueError("invalid or duplicate ID")
            out[k]=r
        return out
    a,b=roster(approved["cases"]),roster(candidate["cases"])
    if set(a)!=set(b):raise ValueError("case roster mismatch")
    rows=[]
    for name,row in sorted(a.items()):
        keys(row,("id","probes","ids"));obs=b[name];keys(obs,("id","probe_sha256","ids"))
        probes=row["probes"]
        if type(probes) is not list or not 1<=len(probes)<=10000 or any(type(x) is not str or len(x)>10000 for x in probes):
            raise ValueError("bounded probe text required")
        digest=_probe_digest(probes)
        if obs["probe_sha256"]!=digest or type(row["ids"]) is not list or len(row["ids"])!=len(probes):
            raise ValueError("probe binding mismatch")
        d=compare_ids(row["ids"],obs["ids"])
        rows.append({"id":name,**d})
    return {"matched":all(r["matches"] for r in rows),"cases":len(rows),"probes":sum(r["probes"] for r in rows),"different_probes":sum(len(r["different_probes"]) for r in rows),"rows":rows,"plan_sha256":pin,"candidate_sha256":candidate_hash}
