"""Compare approved versus restored token IDs; no model execution."""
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
    import hashlib,json,re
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
        digest=hashlib.sha256(json.dumps(probes,ensure_ascii=True,separators=(",",":")).encode("ascii")).hexdigest()
        if obs["probe_sha256"]!=digest or type(row["ids"]) is not list or len(row["ids"])!=len(probes):
            raise ValueError("probe binding mismatch")
        d=compare_ids(row["ids"],obs["ids"])
        rows.append({"id":name,**d})
    return {"matched":all(r["matches"] for r in rows),"cases":len(rows),"probes":sum(r["probes"] for r in rows),"different_probes":sum(len(r["different_probes"]) for r in rows),"rows":rows,"plan_sha256":pin,"candidate_sha256":candidate_hash}
