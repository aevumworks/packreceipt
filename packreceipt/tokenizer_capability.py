"""Check required source spans and complete no-template token windows, separately from IDs."""
import hashlib
import re
from .generation_stop_review import read_config


def keys(obj,wanted):
    if type(obj) is not dict or set(obj)!=set(wanted):raise ValueError("invalid capture fields")


def ids(value):
    if type(value) is not list or not 1<=len(value)<=10000 or any(type(i) is not int or not 0<=i<2**32 for i in value):
        raise ValueError("bounded uint32 ID list required")
    return value


def roster(rows):
    if type(rows) is not list or not 1<=len(rows)<=256:raise ValueError("bounded named roster required")
    out={}
    for row in rows:
        if type(row) is not dict:raise ValueError("case object required")
        k=row.get("id")
        if type(k) is not str or not re.fullmatch(r"[A-Za-z0-9_.-]{1,100}",k) or k in out:raise ValueError("invalid or duplicate case ID")
        out[k]=row
    return out


def source_digest(text):
    if type(text) is not str or not 1<=len(text)<=100000:raise ValueError("bounded source text required")
    return hashlib.sha256(text.encode("utf8")).hexdigest()


def span(value,n,texts):
    keys(value,("token_index","source_index","start","end"))
    i,o,a,b=(value[k] for k in ("token_index","source_index","start","end"))
    if any(type(v) is not int for v in (i,o,a,b)) or not 0<=i<n or not 0<=o<len(texts) or not 0<=a<b<=len(texts[o]):
        raise ValueError("out-of-range codepoint span")
    return value


def expected_windows(full,budget,stride,direction):
    ids(full)
    if len(set(full))!=len(full):raise ValueError("unique token IDs required by window profile")
    if type(budget) is not int or not 1<=budget<len(full) or type(stride) is not int or not 0<=stride<budget or direction not in ("left","right"):
        raise ValueError("invalid no-template window policy")
    x=full if direction=="right" else full[::-1]
    rows=[]
    for i in range(0,len(x),budget-stride):
        a=x[i:i+budget];rows.append(a if direction=="right" else a[::-1])
        if len(rows)>1000 or sum(map(len,rows))>100000:raise ValueError("window budget")
        if i+budget>=len(x):break
    return rows


def expected_template_windows(full,max_length,stride,direction,prefix,suffix):
    ids(full)
    for tokens in (prefix,suffix):
        if type(tokens) is not list or len(tokens)>64 or (tokens and not ids(tokens)):
            raise ValueError("bounded special ID template required")
    special=prefix+suffix
    if not special or set(special)&set(full) or type(max_length) is not int:
        raise ValueError("disjoint explicit special IDs required by template profile")
    windows=expected_windows(full,max_length-len(special),stride,direction)
    return [{"ids":prefix+row+suffix,"special_mask":[1]*len(prefix)+[0]*len(row)+[1]*len(suffix)} for row in windows]


def template_row(row):
    keys(row,("ids","special_mask"))
    tokens=ids(row["ids"]);mask=row["special_mask"]
    if mask is not None and (type(mask) is not list or len(mask)!=len(tokens) or any(type(v) is not int or v not in (0,1) for v in mask)):
        raise ValueError("invalid special token mask")
    return row


def template_result(plan,obs,name):
    keys(plan,("id","source","full_ids","max_length","stride","direction","prefix_ids","suffix_ids"))
    keys(obs,("id","source_sha256","full_ids","leading","windows"))
    if obs["source_sha256"]!=source_digest(plan["source"]):raise ValueError("window source identity mismatch")
    full=ids(plan["full_ids"]);actual_full=ids(obs["full_ids"]);leading=template_row(obs["leading"])
    expected=expected_template_windows(full,plan["max_length"],plan["stride"],plan["direction"],plan["prefix_ids"],plan["suffix_ids"])
    received=obs["windows"]
    lead_ids=leading["ids"]==expected[0]["ids"]
    lead_mask=("unavailable" if leading["special_mask"] is None else "matched" if leading["special_mask"]==expected[0]["special_mask"] else "different")
    if received is None:
        state="unavailable";covered=len(set(leading["ids"])&set(full))
    else:
        if type(received) is not list or not 1<=len(received)<=1000 or any(not template_row(row) for row in received) or sum(len(r["ids"]) for r in received)>100000 or received[0]!=leading:
            raise ValueError("invalid observed template window roster")
        covered=len({i for row in received for i in row["ids"]}&set(full))
        if len(received)!=len(expected) or any(a["ids"]!=b["ids"] or (a["special_mask"] is not None and a["special_mask"]!=b["special_mask"]) for a,b in zip(received,expected)):
            state="different"
        elif any(row["special_mask"] is None for row in received):state="unavailable"
        else:state="matched"
    return {"kind":"window","id":name,"ids_match":full==actual_full,"leading_match":lead_ids and lead_mask=="matched",
            "leading_ids_match":lead_ids,"leading_mask_status":lead_mask,"window_status":state,
            "covered_positions":covered,"expected_positions":len(full)}


def review_path(approved_path,candidate_path,pin):
    approved,actual_pin=read_config(approved_path);candidate,digest=read_config(candidate_path)
    if actual_pin!=pin or not re.fullmatch(r"[a-f0-9]{64}",pin):raise ValueError("unapproved plan")
    keys(approved,("schema","pairs","windows"));keys(candidate,("schema","plan_sha256","pairs","windows"))
    version={"token-capability-plan-v1":"v1","token-capability-plan-v2":"v2"}.get(approved["schema"]) if type(approved["schema"]) is str else None
    if version is None or candidate["schema"]!="token-capability-capture-"+version or candidate["plan_sha256"]!=pin:
        raise ValueError("unapproved capture")
    out=[]
    for kind in ("pairs","windows"):
        if version=="v2" and kind=="pairs" and approved[kind]==[] and candidate[kind]==[]:continue
        a,b=roster(approved[kind]),roster(candidate[kind])
        if a.keys()!=b.keys():raise ValueError("case roster differs")
        for name,plan in sorted(a.items()):
            obs=b[name]
            if kind=="pairs":
                keys(plan,("id","inputs","ids","span"));keys(obs,("id","source_sha256","ids","span"))
                texts=plan["inputs"]
                if type(texts) is not list or len(texts)!=2 or obs["source_sha256"]!=[source_digest(t) for t in texts]:
                    raise ValueError("pair source identity mismatch")
                ex=ids(plan["ids"]);got=ids(obs["ids"]);want=span(plan["span"],len(ex),texts)
                received=obs["span"]
                state="unavailable" if received is None else "matched" if span(received,len(got),texts)==want else "different"
                out.append({"kind":"pair","id":name,"ids_match":ex==got,"span_status":state})
            elif version=="v2":
                out.append(template_result(plan,obs,name))
            else:
                keys(plan,("id","source","full_ids","max_length","stride","direction"));keys(obs,("id","source_sha256","full_ids","leading_ids","windows"))
                if obs["source_sha256"]!=source_digest(plan["source"]):raise ValueError("window source identity mismatch")
                full=ids(plan["full_ids"]);actual_full=ids(obs["full_ids"]);leading=ids(obs["leading_ids"])
                wanted=expected_windows(full,plan["max_length"],plan["stride"],plan["direction"])
                received=obs["windows"]
                if received is None:
                    state="unavailable";covered=len(set(leading)&set(full))
                else:
                    if type(received) is not list or not 1<=len(received)<=1000 or any(not ids(row) for row in received) or sum(map(len,received))>100000 or received[0]!=leading:
                        raise ValueError("invalid observed window roster")
                    state="matched" if received==wanted else "different";covered=len({i for row in received for i in row}&set(full))
                out.append({"kind":"window","id":name,"ids_match":full==actual_full,"leading_match":leading==wanted[0],
                            "window_status":state,"covered_positions":covered,"expected_positions":len(full)})
    return {"scope":"required_codepoint_source_spans_and_fixed_prefix_suffix_template_windows" if version=="v2" else "required_codepoint_source_spans_and_unique_id_no_template_windows",
            "plan_sha256":pin,"candidate_sha256":digest,"matched":all(r["ids_match"] and
                (r.get("span_status")=="matched" if r["kind"]=="pair" else r["window_status"]=="matched" and r["leading_match"]) for r in out),"rows":out}
