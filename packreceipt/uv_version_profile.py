"""Narrow numeric suffix compatibility preflight for the observed uv versions.

Does not implement general PEP 440 or make a claim that a version is invalid.
"""
import re
MAX_OBSERVED="18446744073709551614"

def assess_suffix(version):
    if type(version) is not str or len(version)>256:
        raise ValueError("bounded canonical version required")
    m=re.fullmatch(r"((?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){1,3})(\.dev|\.post|a|b|rc)(0|[1-9][0-9]*)",version)
    if m is None:raise ValueError("canonical suffix profile required")
    release,_,suffix=m.groups()
    if any(len(p)>8 for p in release.split(".")):
        raise ValueError("release components outside sampled profile")
    exceeds=(len(suffix),suffix)>(len(MAX_OBSERVED),MAX_OBSERVED)
    return {"version":version,"numeric_suffix":suffix,"outside_observed_uv_suffix_limit":exceeds}


def review_path(contract,pin):
    """Review a separately approved map of selected canonical suffix versions."""
    from .pip_plan_review import read,canonical
    plan,digest=read(contract)
    if digest!=pin:raise ValueError("approved roster digest")
    if type(plan) is not dict or set(plan)!={"schema","distributions"} or plan["schema"]!="uv-suffix-plan-v1":
        raise ValueError("unsupported version roster")
    roster=plan["distributions"]
    if type(roster) is not dict or not 1<=len(roster)<=4096:
        raise ValueError("bounded nonempty distribution map")
    results=[]
    for name,version in sorted(roster.items()):
        if canonical(name)!=name:raise ValueError("canonical distribution name required")
        results.append({"distribution":name,**assess_suffix(version)})
    outside=[r["distribution"] for r in results if r["outside_observed_uv_suffix_limit"]]
    return {"matched":not outside,"approved_sha256":digest,
            "profile":"uv-0.13.15-and-0.14.0-numeric-suffix",
            "checked":len(results),"outside_limit":outside,"results":results}
