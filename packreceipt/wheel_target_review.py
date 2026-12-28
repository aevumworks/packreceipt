"""Compare pinned direct-purelib wheel payload and metadata roster after pip --target."""
import argparse
import csv
import hashlib
import io
import json
from email.parser import BytesParser
from pathlib import Path
import re
import sys
import zipfile
import zlib

from .import_origin_review import checked, file_bytes
from .wheel_record import review as record_review, MAX_BYTES, MAX_MEMBER
from .wheel_tag_review import review_declarations


def canonical(name):
    if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}", name):
        raise ValueError("ordinary distribution name required")
    return re.sub(r"[-_.]+", "-", name).lower()


def identity(raw):
    if len(raw) > 1024*1024:
        raise ValueError("metadata budget")
    msg = BytesParser().parsebytes(raw, headersonly=True)
    names, versions = msg.get_all("Name", []), msg.get_all("Version", [])
    if len(names) != 1 or len(versions) != 1 or not re.fullmatch(r"[A-Za-z0-9.+!_-]{1,128}", versions[0]):
        raise ValueError("invalid distribution metadata")
    return canonical(names[0]), versions[0]


def review(wheel, pin, root):
    wheel, root = Path(wheel), checked(root, "dir")
    raw = file_bytes(wheel, MAX_BYTES)
    if not isinstance(pin, str) or hashlib.sha256(raw).hexdigest() != pin:
        raise ValueError("approved wheel pin mismatch")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        record = record_review(archive)
        tags = review_declarations(archive, wheel.name, record, require_universal=True)
        if not tags["matched"]:
            raise ValueError("approved wheel lacks valid universal RECORD")
        members = [x.filename for x in archive.infolist() if not x.is_dir()]
        meta, = [n for n in members if n.endswith(".dist-info/METADATA")]
        dist = meta.rsplit("/", 1)[0]
        if "/" in dist or any(n.split("/")[0].endswith(".data") for n in members):
            raise ValueError("remapped or nested wheel layout unsupported")
        if any(n.split("/")[0].endswith(".dist-info") and not n.startswith(dist+"/") for n in members):
            raise ValueError("ambiguous metadata in approved wheel")
        name, version = identity(archive.read(meta))
        stem, dist_version = dist[:-10].rsplit("-",1)
        if canonical(stem) != name or dist_version != version:
            raise ValueError("wheel metadata directory disagrees with Name or Version")
        # Do not trust installed RECORD, which pip legitimately rewrites.
        payload = [n for n in members if not n.startswith(dist+"/")]
        metadata = [n for n in members if n.startswith(dist+"/") and n != dist+"/RECORD"]
        if not payload:
            raise ValueError("wheel has no direct payload")
        issues = []
        for group, paths in (("payload", payload), ("metadata", metadata)):
            for path in sorted(paths):
                try:
                    delivered = file_bytes(root/path, MAX_MEMBER)
                except FileNotFoundError:
                    issues.append({"group":group, "path":path, "status":"missing"})
                else:
                    if hashlib.sha256(delivered).digest() != hashlib.sha256(archive.read(path)).digest():
                        issues.append({"group":group, "path":path, "status":"wrong_bytes"})
    roster = []
    entries = sorted(root.iterdir(), key=lambda p:p.name)
    if len(entries)>10000:
        raise ValueError("target entry budget")
    for path in entries:
        if not path.name.lower().endswith(".dist-info") or "-" not in path.name[:-10]:
            continue
        stem = path.name[:-10].rsplit("-",1)[0]
        if canonical(stem) != name:
            continue
        checked(path, "dir")
        observed_name, observed_version = identity(file_bytes(path/"METADATA", 1024*1024))
        roster.append({"directory":path.name, "name":observed_name, "version":observed_version})
    expected = [{"directory":dist, "name":name, "version":version}]
    return {"scope":"pinned_direct_purelib_target", "matched":not issues and roster==expected,
            "payload_members":len(payload), "metadata_members":len(metadata),
            "expected_roster":expected, "observed_roster":roster, "issues":issues}


def add_arguments(ap):
    ap.add_argument("wheel",type=Path)
    ap.add_argument("root",type=Path)
    ap.add_argument("--require-approved-sha256",required=True)


def run_args(args):
    try:
        result=review(args.wheel,args.require_approved_sha256,args.root)
    except (OSError,ValueError,RuntimeError,zipfile.BadZipFile,OverflowError,csv.Error,zlib.error,EOFError):
        print("Wheel target evidence unavailable.",file=sys.stderr)
        return 2
    print(json.dumps(result,sort_keys=True,indent=2))
    return int(not result["matched"])


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    add_arguments(ap)
    return run_args(ap.parse_args())


if __name__ == "__main__":
    raise SystemExit(main())
