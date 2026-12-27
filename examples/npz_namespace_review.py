"""Inspect the member-name namespace of a bounded, ordinary NumPy NPZ archive."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import stat
from zipfile import BadZipFile, ZipFile

MAX_BYTES = 64 * 1024 * 1024
MAX_MEMBERS = 8192
MAX_NAME = 1024


def review(path):
    """Check exact raw duplicates and logical-key/raw-member alias collisions.

    Only regular .npy member names are supported. No payload is read or loaded;
    this is not a ZIP integrity or NumPy array schema check.
    """
    path = Path(path)
    if not path.is_file():
        raise ValueError("regular local archive required")
    with path.open("rb") as stream:
        before = os.fstat(stream.fileno())
        if not stat.S_ISREG(before.st_mode) or before.st_size > MAX_BYTES:
            raise ValueError("ordinary local archive within byte budget required")
        with ZipFile(stream) as archive:
            members = archive.infolist()
            if not members or len(members) > MAX_MEMBERS:
                raise ValueError("member budget or empty archive")
            names = []
            for member in members:
                name = member.filename
                if (member.is_dir() or name != member.orig_filename
                        or not name.endswith(".npy") or len(name) > MAX_NAME
                        or len(name) <= 4 or any(ord(c) < 32 for c in name)
                        or member.flag_bits & 1):
                    raise ValueError("unsupported member declaration")
                names.append(name)
        after = os.fstat(stream.fileno())
        if (before.st_size, before.st_mtime_ns, before.st_ctime_ns) != (
                after.st_size, after.st_mtime_ns, after.st_ctime_ns):
            raise ValueError("archive changed during review")
    raw = Counter(names)
    # NumPy 2.3.5 maps both stripped names and full member names to members,
    # then gives full member names precedence. This is a conservative
    # namespace uniqueness policy, independent of member order.
    logical = {name[:-4]: name for name in raw}
    conflicts = [
        {"key": key, "intended_member": member, "raw_alias": key}
        for key, member in sorted(logical.items()) if key in raw
    ]
    duplicates = [{"member": name, "count": count}
                  for name, count in sorted(raw.items()) if count > 1]
    return {"scope": "npz_member_namespace_only",
            "matched": not (duplicates or conflicts),
            "members": len(names), "distinct_member_names": len(raw),
            "duplicate_members": duplicates, "raw_alias_conflicts": conflicts,
            "payload_checked": False}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    args = parser.parse_args(argv)
    try:
        result = review(args.archive)
    except (OSError, ValueError, BadZipFile, NotImplementedError, RuntimeError):
        parser.exit(2, "NPZ namespace evidence unavailable\n")
    print(json.dumps(result, sort_keys=True))
    return int(not result["matched"])


if __name__ == "__main__":
    raise SystemExit(main())
