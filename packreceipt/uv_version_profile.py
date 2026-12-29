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
