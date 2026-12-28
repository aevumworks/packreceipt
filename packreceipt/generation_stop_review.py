"""Compare explicitly approved and delivered EOS declarations, no model execution."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
from .core import file_stamp, is_link

MAX_CONFIG_BYTES=8*1024*1024

def _pairs(pairs):
    result={}
    for key,value in pairs:
        if key in result:raise ValueError("duplicate JSON member")
        result[key]=value
    return result

def _nonfinite(_):
    raise ValueError("nonfinite JSON constant")

def read_config(path):
    path=Path(path)
    initial=path.lstat()
    if is_link(initial) or not stat.S_ISREG(initial.st_mode) or initial.st_size>MAX_CONFIG_BYTES:
        raise ValueError("ordinary bounded configuration required")
    with path.open("rb") as f:
        opened=os.fstat(f.fileno())
        # As in the folder scanner, Windows lstat/fstat may expose
        # different ctime values. Check identity, size and mtime across
        # APIs; compare all stamp fields within each API.
        if file_stamp(opened)[:4]!=file_stamp(initial)[:4]:
            raise ValueError("configuration changed before reading")
        raw=f.read(MAX_CONFIG_BYTES+1)
        if (len(raw)>MAX_CONFIG_BYTES or len(raw)!=initial.st_size
                or file_stamp(os.fstat(f.fileno()))!=file_stamp(opened)):
            raise ValueError("configuration changed during reading")
    if file_stamp(path.lstat())!=file_stamp(initial):
        raise ValueError("configuration replaced during reading")
    return json.loads(raw,object_pairs_hook=_pairs,parse_constant=_nonfinite),hashlib.sha256(raw).hexdigest()



def eos_ids(config):
    if not isinstance(config,dict) or "eos_token_id" not in config:
        raise ValueError("explicit EOS declaration required")
    values=config["eos_token_id"]
    if type(values) is int:values=[values]
    if (not isinstance(values,list) or not 1<=len(values)<=1024
        or any(type(x) is not int or not 0<=x<2**31 for x in values)
        or len(set(values))!=len(values)):
        raise ValueError("invalid or duplicate EOS token")
    return sorted(values)


def review(approved,candidate):
    a,b=set(eos_ids(approved)),set(eos_ids(candidate))
    return {"matched":a==b,"approved_ids":sorted(a),"candidate_ids":sorted(b),
            "missing_ids":sorted(a-b),"unexpected_ids":sorted(b-a)}


def stop_index(ids,config):
    """Synthetic token-index observation, not a model generation loop."""
    ends=set(eos_ids(config))
    if (not isinstance(ids,list) or len(ids)>100000
            or any(type(x) is not int or not 0<=x<2**31 for x in ids)):
        raise ValueError("invalid bounded token sequence")
    return next((i for i,t in enumerate(ids) if t in ends),None)


def add_arguments(parser):
    parser.add_argument("approved",type=Path)
    parser.add_argument("candidate",type=Path)
    parser.add_argument("--require-approved-sha256",required=True)


def run_args(args):
    try:
        approved,pin=read_config(args.approved)
        if pin!=args.require_approved_sha256:
            raise ValueError("approved config digest mismatch")
        delivered,_=read_config(args.candidate)
        result=review(approved,delivered)
    except (OSError,ValueError,TypeError,RecursionError):
        print("Invalid or unpinned EOS declaration.",file=sys.stderr)
        return 2
    print(json.dumps(result,sort_keys=True))
    return 0 if result["matched"] else 1


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    add_arguments(parser)
    return run_args(parser.parse_args(argv))
