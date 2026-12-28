"""Verify a complete pinned wheel set and settled pip --target installation."""
import argparse
import csv
from itertools import islice
import json
from pathlib import Path
import sys
import zipfile
import zlib

from .generation_stop_review import read_config
from .import_origin_review import checked, file_bytes
from .pip_plan_review import approved_contract, canonical, wheelhouse_review
from .wheel_target_review import identity, review as target_review


def review(contract, pin, wheelhouse, root):
    value, digest = read_config(contract)
    if digest != pin:
        raise ValueError("approved contract pin mismatch")
    approved = approved_contract(value)
    if len(approved) > 128:
        raise ValueError("target wheel count budget")
    wheelhouse, root = checked(wheelhouse, "dir"), checked(root, "dir")
    inventory = wheelhouse_review(approved, wheelhouse)
    base = {"scope":"complete_pinned_direct_purelib_target",
            "contract_sha256":digest,"wheelhouse":inventory}
    if not inventory["matched"]:
        return {**base,"matched":False,"target_checked":False,"wheels":[]}
    observations = []
    candidates = sorted(islice(wheelhouse.iterdir(),129),key=lambda p:p.name)
    if len(candidates) != len(approved):
        raise ValueError("wheelhouse changed after inventory")
    seen = set()
    for wheel in candidates:
        if not wheel.name.endswith(".whl"):
            raise ValueError("unsupported wheelhouse entry")
        name = canonical(wheel.name[:-4].rsplit("-",3)[0].split("-")[0])
        if name not in approved or name in seen:
            raise ValueError("wheelhouse identity changed after inventory")
        seen.add(name)
        row = approved[name]
        r = target_review(wheel,row["sha256"],root)
        # Bind the archive's internal metadata to the independently approved
        # canonical distribution name and literal version, not just filename.
        expected, = r["expected_roster"]
        if expected["name"] != name or expected["version"] != row["version"]:
            raise ValueError("approved internal distribution identity differs")
        observations.append({"distribution":name,**r})
    entries = list(islice(root.iterdir(),10001))
    if len(entries)>10000:
        raise ValueError("target entry budget")
    actual = []
    for p in entries:
        lower = p.name.lower()
        if lower.endswith(".egg-info"):
            raise ValueError("legacy egg metadata unsupported")
        if not lower.endswith(".dist-info"):
            continue
        checked(p,"dir")
        name, version = identity(file_bytes(p/"METADATA",1024*1024))
        actual.append({"directory":p.name,"name":name,"version":version})
    expected = sorted([i["expected_roster"][0] for i in observations],key=lambda x:x["directory"])
    actual.sort(key=lambda x:x["directory"])
    return {**base,"matched":actual==expected and all(r["matched"] for r in observations),
            "target_checked":True,"metadata_roster_matches":actual==expected,
            "expected_roster":expected,"observed_roster":actual,"wheels":observations}


def add_arguments(parser):
    parser.add_argument("contract",type=Path)
    parser.add_argument("wheelhouse",type=Path)
    parser.add_argument("root",type=Path)
    parser.add_argument("--require-contract-sha256",required=True)


def run_args(args):
    try:
        result=review(args.contract,args.require_contract_sha256,args.wheelhouse,args.root)
    except (OSError,ValueError,RuntimeError,zipfile.BadZipFile,OverflowError,csv.Error,zlib.error,EOFError):
        print("Pip target evidence unavailable.",file=sys.stderr)
        return 2
    print(json.dumps(result,sort_keys=True,indent=2))
    return int(not result["matched"])
