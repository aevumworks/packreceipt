"""Compare a trusted local ZIP to ordinary blobs of one independently pinned Git commit."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
from zipfile import BadZipFile
from zlib import error as CompressionError

from packreceipt.core import SCHEMA, ReceiptError, validate_manifest
from examples.zip_manifest_review import compare, MAX_FILES, MAX_BYTES, MAX_MEMBER


def tree_inventory(repo, commit):
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise ReceiptError("expected exact 40-character Git commit SHA")

    def git(*args):
        return subprocess.check_output(["git", "-C", str(repo), *args], timeout=30)

    if git("rev-parse", "--verify", commit + "^{commit}").decode("ascii").strip() != commit:
        raise ReceiptError("not the exact approved commit")
    entries = git("ls-tree", "-rz", "--full-tree", commit).split(b"\x00")[:-1]
    if len(entries) > MAX_FILES:
        raise ReceiptError("Git tree exceeds review budget")
    rows, total, executables = [], 0, set()
    for entry in entries:
        head, raw_path = entry.split(b"\t", 1)
        mode, kind, oid = head.decode("ascii").split()
        if mode not in ("100644", "100755") or kind != "blob":
            raise ReceiptError("only ordinary committed file blobs are supported")
        length = int(git("cat-file", "-s", oid))
        total += length
        if length > MAX_MEMBER or total > MAX_BYTES:
            raise ReceiptError("Git tree exceeds content review budget")
        data = git("cat-file", "blob", oid)
        if len(data) != length:
            raise ReceiptError("Git blob length changed")
        name = raw_path.decode("utf-8")
        rows.append({"path": name, "size": length,
                     "sha256": hashlib.sha256(data).hexdigest()})
        if mode == "100755":
            executables.add(name)
    return (validate_manifest({"schema": SCHEMA, "algorithm": "sha256",
                               "label": commit, "files": rows}), executables)


def tree_manifest(repo, commit):
    return tree_inventory(repo, commit)[0]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository", type=Path)
    parser.add_argument("commit")
    parser.add_argument("archive", type=Path)
    parser.add_argument("--strip-prefix")
    parser.add_argument("--require-executables", action="store_true",
                        help="require explicit UNIX owner-execute metadata for Git 100755 files")
    args = parser.parse_args()
    try:
        manifest, executables = tree_inventory(args.repository, args.commit)
        result = compare(manifest, args.archive, strip_prefix=args.strip_prefix,
                         required_executables=executables if args.require_executables else None)
    except (OSError, ValueError, TypeError, KeyError, RuntimeError, BadZipFile, EOFError, CompressionError, subprocess.SubprocessError) as exc:
        parser.exit(2, f"Unable to review pinned Git ZIP: {exc}\n")
    print(json.dumps({"approved_commit": args.commit, **result}))
    return int(not result["matched"])


if __name__ == "__main__":
    raise SystemExit(main())
