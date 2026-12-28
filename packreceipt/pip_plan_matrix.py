"""Aggregate independent wheel-identity checks across named caller-admitted runs."""
from pathlib import Path
import re
from .pip_plan_review import read,approved_contract,observed_plan

LABEL=re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,79}\Z")


def review(contract,pin,reports):
    raw,digest=read(contract)
    if digest!=pin or type(raw) is not dict or set(raw)!={"roster","cases"}:
        raise ValueError("matrix approval required")
    roster=approved_contract(raw["roster"])
    names=raw["cases"]
    if type(names) is not list or not 1<=len(names)<=128 or any(type(n) is not str or not LABEL.fullmatch(n) for n in names) or len(set(names))!=len(names):
        raise ValueError("invalid approved case roster")
    paths={};used=set()
    for label,path in reports:
        resolved=Path(path).resolve()
        if label not in names or label in paths or resolved in used:
            raise ValueError("duplicate or unapproved report mapping")
        paths[label]=resolved;used.add(resolved)
    cases=[]
    for name in names:
        if name not in paths:
            cases.append({"case":name,"status":"unavailable","reason":"missing_report"})
            continue
        try:
            report,report_sha=read(paths[name])
            observed=observed_plan(report)
            shared=roster.keys()&observed.keys()
            differences={"missing":sorted(roster.keys()-observed.keys()),
                         "unexpected":sorted(observed.keys()-roster.keys()),
                         "version_changed":sorted(k for k in shared if roster[k]["version"]!=observed[k]["version"]),
                         "sha256_changed":sorted(k for k in shared if roster[k]["sha256"]!=observed[k]["sha256"])}
            cases.append({"case":name,"status":"different" if any(differences.values()) else "matched",
                          "report_sha256":report_sha,**differences})
        except (ValueError,OSError,TypeError,KeyError,RecursionError):
            cases.append({"case":name,"status":"unavailable","reason":"invalid_report"})
    counts={k:sum(c["status"]==k for c in cases) for k in ("matched","different","unavailable")}
    status="different" if counts["different"] else "unavailable" if counts["unavailable"] else "matched"
    return {"scope":"admitted_exact_pip_plan_matrix","status":status,"contract_sha256":digest,
            "counts":counts,"cases":cases}


def exit_code(result):
    return {"matched":0,"different":1,"unavailable":2}[result["status"]]
