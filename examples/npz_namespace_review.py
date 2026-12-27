"""Inspect the member-name namespace of a bounded, ordinary NumPy NPZ archive."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import stat
from zipfile import BadZipFile, ZipFile

MAX_BYTES = 256 * 1024 ** 3
MAX_METADATA_READ = 8 * 1024 * 1024
MAX_MEMBERS = 8192
MAX_NAME = 1024


class BudgetedReader:
    """Bound reads requested by ZipFile, including its end-record search."""
    def __init__(self, stream, size, budget=MAX_METADATA_READ):
        self.stream = stream
        self.size = size
        self.remaining = budget
        self.read_bytes = 0

    def tell(self):
        return self.stream.tell()

    def seek(self, offset, whence=os.SEEK_SET):
        return self.stream.seek(offset, whence)

    def seekable(self):
        return True

    def read(self, size=-1):
        available = max(0, self.size - self.tell())
        requested = available if size < 0 else min(size, available)
        if requested > self.remaining:
            raise ValueError("ZIP metadata read budget exceeded")
        data = self.stream.read(requested)
        self.remaining -= len(data)
        self.read_bytes += len(data)
        return data


def review(path):
    """Check exact raw duplicates and logical-key/raw-member alias collisions.

    Only regular .npy member names are supported. No array member is opened;
    this is not a ZIP integrity or NumPy array schema check.
    """
    path = Path(path)
    if not path.is_file():
        raise ValueError("regular local archive required")
    with path.open("rb") as stream:
        before = os.fstat(stream.fileno())
        if not stat.S_ISREG(before.st_mode) or before.st_size > MAX_BYTES:
            raise ValueError("ordinary local archive within byte budget required")
        reader = BudgetedReader(stream, before.st_size)
        with ZipFile(reader) as archive:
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
    # NumPy 2.3.5 and 2.5.5 map both stripped names and full member names to members,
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
            "payload_checked": False, "metadata_bytes_read": reader.read_bytes}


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
