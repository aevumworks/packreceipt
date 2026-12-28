"""Compare explicitly approved and delivered EOS declarations, no model execution."""
import argparse
import json
from pathlib import Path
from examples.chat_token_review import read_json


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


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("approved",type=Path)
    parser.add_argument("candidate",type=Path)
    parser.add_argument("--require-approved-sha256",required=True)
    args=parser.parse_args()
    try:
        approved,pin=read_json(args.approved)
        if pin!=args.require_approved_sha256:
            raise ValueError("approved config digest mismatch")
        delivered,_=read_json(args.candidate)
        result=review(approved,delivered)
    except (OSError,ValueError,TypeError,RecursionError):
        parser.exit(2,"Invalid or unpinned EOS declaration.\n")
    print(json.dumps(result,sort_keys=True))
    return 0 if result["matched"] else 1


if __name__=="__main__":
    raise SystemExit(main())
