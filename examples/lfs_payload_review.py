"""Read-only comparison of an approved canonical Git LFS pointer to one payload."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat

from packreceipt.core import ReceiptError, file_stamp, is_link

POINTER_LIMIT = 1024
POINTER = re.compile(
    rb"version https://git-lfs.github.com/spec/v1\n"
    rb"oid sha256:([0-9a-f]{64})\nsize (0|[1-9][0-9]{0,18})\n"
)


def parse_pointer(data):
    match = POINTER.fullmatch(data)
    if not match:
        return None
    size = int(match[2])
    if size > 2**63 - 1:
        return None
    return match[1].decode("ascii"), size


def regular_stamp(path):
    for ancestor in path.parents:
        info = ancestor.lstat()
        if is_link(info) or not stat.S_ISDIR(info.st_mode):
            raise ReceiptError("Linked or non-directory ancestor is not supported")
    info = path.lstat()
    if is_link(info) or not stat.S_ISREG(info.st_mode):
        raise ReceiptError("Expected a regular file, not a link or special file")
    return file_stamp(info)


def read_stable(path, *, small_only=False, expected_size=None):
    path = Path(path).absolute()
    stamp = regular_stamp(path)
    size = stamp[2]
    if small_only and size > POINTER_LIMIT:
        raise ReceiptError("Approved pointer exceeds the review limit")
    with path.open("rb") as stream:
        opened = file_stamp(os.fstat(stream.fileno()))
        # Windows lstat and fstat may disagree on ctime. Compare common
        # identity/size/mtime across APIs, then full stamps within each API.
        if opened[:4] != stamp[:4]:
            raise ReceiptError("File changed before read")
        digest = None
        prefix = b""
        if size <= POINTER_LIMIT:
            prefix = stream.read(POINTER_LIMIT + 1)
            if len(prefix) != size:
                raise ReceiptError("File length changed during read")
            digest = hashlib.sha256(prefix).hexdigest()
        elif not small_only and size == expected_size:
            h = hashlib.sha256()
            seen = 0
            while block := stream.read(1024 * 1024):
                h.update(block)
                seen += len(block)
            if seen != size:
                raise ReceiptError("File length changed during read")
            digest = h.hexdigest()
        if file_stamp(os.fstat(stream.fileno())) != opened or regular_stamp(path) != stamp:
            raise ReceiptError("File changed during review")
    return size, prefix, digest


def review(pointer_path, payload_path):
    _, raw, _ = read_stable(pointer_path, small_only=True)
    expected = parse_pointer(raw)
    if expected is None:
        raise ReceiptError("Expected a canonical three-line Git LFS v1 SHA-256 pointer")
    digest, size = expected
    try:
        actual_size, small, actual_digest = read_stable(payload_path, expected_size=size)
    except FileNotFoundError:
        return {"status": "missing", "expected_bytes": size, "observed_bytes": None}
    if actual_size == size and actual_digest == digest:
        status = "match"
    elif parse_pointer(small) is not None:
        status = "unhydrated_pointer" if small == raw else "different_pointer"
    elif actual_size != size:
        status = "size_mismatch"
    else:
        status = "digest_mismatch"
    return {"status": status, "expected_bytes": size, "observed_bytes": actual_size}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pointer", type=Path)
    parser.add_argument("payload", type=Path)
    args = parser.parse_args()
    try:
        result = review(args.pointer, args.payload)
    except (OSError, ValueError, TypeError) as exc:
        parser.exit(2, f"Cannot review: {exc}\n")
    print(json.dumps(result))
    return int(result["status"] != "match")


if __name__ == "__main__":
    raise SystemExit(main())
