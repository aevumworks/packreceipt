"""Compare selected padded token IDs and binary attention-mask arrays, not inference."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys
from .chat_token_review import read_json

FIELDS={"id","token_count","active_count","token_sha256","mask_sha256","active_token_sha256","terminal_active"}

def _array_digests(ids, mask):
    # Preserve the canonical JSON array preimage, using bounded pieces.
    # Empty active chunks must not introduce separators or phantom tokens.
    hashes=[hashlib.sha256(b"[") for _ in range(3)]
    started=[False]*3
    active_count=0
    for p in range(0,len(ids),4096):
        token_chunk=ids[p:p+4096];mask_chunk=mask[p:p+4096]
        active=[x for x,m in zip(token_chunk,mask_chunk) if m]
        active_count+=len(active)
        for i,chunk in enumerate((token_chunk,mask_chunk,active)):
            if not chunk:continue
            if started[i]:hashes[i].update(b",")
            hashes[i].update(json.dumps(chunk,separators=(",",":")).encode()[1:-1])
            started[i]=True
    for h in hashes:h.update(b"]")
    return active_count,*(h.hexdigest() for h in hashes)


def observe(rows):
    if not isinstance(rows,list) or not 1<=len(rows)<=100:raise ValueError("bounded batch required")
    seen=set();result=[];width=None
    for row in rows:
        if not isinstance(row,dict) or set(row)!={"id","input_ids","attention_mask"}:raise ValueError("row shape")
        name,ids,mask=row["id"],row["input_ids"],row["attention_mask"]
        if not isinstance(name,str) or not name or len(name)>100 or name in seen:raise ValueError("row identity")
        if (not isinstance(ids,list) or not isinstance(mask,list) or not 1<=len(ids)<=100000 or len(mask)!=len(ids)
            or any(type(x)is not int or not 0<=x<=2**32-1 for x in ids) or any(type(x)is not int or x not in (0,1) for x in mask)):
            raise ValueError("invalid token or mask arrays")
        if width is None:width=len(ids)
        if len(ids)!=width or not any(mask):raise ValueError("rectangular batch with nonempty active rows required")
        seen.add(name)
        count,token_hash,mask_hash,active_hash=_array_digests(ids,mask)
        result.append(dict(id=name,token_count=len(ids),active_count=count,
                           token_sha256=token_hash,mask_sha256=mask_hash,active_token_sha256=active_hash,
                           terminal_active=bool(mask[-1])))
    return {"schema":"packreceipt.padded-token.v1","rows":result}

def validate(report):
    if not isinstance(report,dict) or set(report)!={"schema","rows"} or report["schema"]!="packreceipt.padded-token.v1" or not isinstance(report["rows"],list) or not 1<=len(report["rows"])<=100:
        raise ValueError("invalid token receipt")
    seen=set();width=None
    for row in report["rows"]:
        if not isinstance(row,dict) or set(row)!=FIELDS:raise ValueError("invalid row")
        if (not isinstance(row["id"],str) or not row["id"] or len(row["id"])>100 or row["id"] in seen
            or type(row["token_count"]) is not int or type(row["active_count"]) is not int
            or not 1<=row["active_count"]<=row["token_count"]<=100000 or type(row["terminal_active"]) is not bool
            or any(not isinstance(row[k],str) or not re.fullmatch("[0-9a-f]{64}",row[k]) for k in ("token_sha256","mask_sha256","active_token_sha256"))):
            raise ValueError("invalid row claims")
        if row["active_count"]==row["token_count"] and (not row["terminal_active"] or row["active_token_sha256"]!=row["token_sha256"]):
            raise ValueError("contradictory fully active row")
        if width is None:width=row["token_count"]
        if row["token_count"]!=width:raise ValueError("not rectangular")
        seen.add(row["id"])
    return report["rows"]

def review(approved,observed):
    a,b=validate(approved),validate(observed)
    am={r["id"]:r for r in a};bm={r["id"]:r for r in b};issues=[]
    if list(am)!=list(bm):issues.append({"difference":"row_order_or_membership"})
    for n in sorted(am.keys()&bm.keys()):
        for k in sorted(FIELDS-{"id"}):
            if am[n][k]!=bm[n][k]:issues.append({"id":n,"difference":k})
    return {"scope":"exact_padded_token_and_mask_receipts","matched":not issues,"issues":issues}

def add_capture_arguments(p):
    p.add_argument("capture",type=Path)
    p.add_argument("--require-input-sha256",help="optional independently retained raw capture hash")

def run_capture(a):
    try:
        data,pin=read_json(a.capture)
        if a.require_input_sha256 is not None and pin!=a.require_input_sha256:
            raise ValueError("raw capture pin mismatch")
        if not isinstance(data,dict) or set(data)!={"schema","rows"} or data["schema"]!="packreceipt.padded-token-capture.v1":
            raise ValueError("explicit raw capture required")
        result=observe(data["rows"])
    except (OSError,ValueError,TypeError,RecursionError):
        print("Padded token capture unavailable or invalid.",file=sys.stderr);return 2
    print(json.dumps(result,sort_keys=True))
    return 0

def add_review_arguments(p):
    p.add_argument("approved",type=Path);p.add_argument("observed",type=Path)
    p.add_argument("--require-approved-sha256",required=True)

def run_review(a):
    try:
        approved,pin=read_json(a.approved)
        if pin!=a.require_approved_sha256:raise ValueError("wrong approval pin")
        observed,_=read_json(a.observed)
        result=review(approved,observed)
    except (OSError,ValueError,TypeError,RecursionError):
        print("Padded token receipt unavailable or unpinned.",file=sys.stderr);return 2
    print(json.dumps(result,sort_keys=True));return int(not result["matched"])

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);add_review_arguments(p)
    return run_review(p.parse_args(argv))

if __name__=="__main__":raise SystemExit(main())
