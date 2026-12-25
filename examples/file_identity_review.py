"""Review explicitly declared same-file or distinct-file pairs on POSIX."""
import argparse
import json
import os
from pathlib import Path
import stat

from packreceipt.core import ReceiptError, is_link, validate_path


def file_identity(root, relative):
    current = root
    parts = relative.split("/")
    try:
        for i, part in enumerate(parts):
            current = current / part
            info = current.lstat()
            if is_link(info):
                raise ReceiptError("Linked path unsupported")
            if i < len(parts) - 1 and not stat.S_ISDIR(info.st_mode):
                raise ReceiptError("Expected a directory parent")
    except FileNotFoundError:
        return None
    if not stat.S_ISREG(info.st_mode) or not info.st_ino:
        raise ReceiptError("Expected ordinary file with available POSIX identity")
    return info.st_dev, info.st_ino


def review(root, expected):
    if os.name != "posix":
        raise ReceiptError("POSIX file identity is unavailable on this host")
    if not isinstance(expected, list) or not 1 <= len(expected) <= 500:
        raise ReceiptError("Expected 1–500 declared path pairs")
    pairs = []
    seen = set()
    for row in expected:
        if not isinstance(row, dict) or set(row) != {"paths", "relation"}:
            raise ReceiptError("Expected paths and relation")
        paths = row["paths"]
        relation = row["relation"]
        if not isinstance(paths, list) or len(paths) != 2:
            raise ReceiptError("Expected two relative paths")
        if relation not in ("same", "distinct"):
            raise ReceiptError("Relation must be same or distinct")
        a, b = (validate_path(p) for p in paths)
        pair = tuple(sorted((a, b)))
        if a == b or pair in seen:
            raise ReceiptError("Expected two distinct path spellings and no repeated pairs")
        seen.add(pair)
        pairs.append((a, b, relation))
    root = root.absolute()
    for parent in (*root.parents, root):
        info = parent.lstat()
        if is_link(info) or not stat.S_ISDIR(info.st_mode):
            raise ReceiptError("Expected a regular directory without linked ancestors")
    identities = {path: file_identity(root, path) for path in
                  sorted({p for a, b, _ in pairs for p in (a, b)})}
    rows = []
    for a, b, relation in pairs:
        x, y = identities[a], identities[b]
        actual = "missing" if x is None or y is None else "same" if x == y else "distinct"
        rows.append({"paths": [a, b], "expected": relation, "actual": actual,
                     "status": "match" if actual == relation else "review"})
    return {"kind": "posix_file_identity_review", "pairs": rows,
            "review_count": sum(row["status"] != "match" for row in rows)}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("expected", type=Path, help="JSON array of declared path pairs")
    args = parser.parse_args(argv)
    try:
        if args.expected.stat().st_size > 1024 * 1024:
            raise ReceiptError("Pair list exceeds 1 MiB")
        result = review(args.root, json.loads(args.expected.read_text(encoding="utf-8")))
    except (OSError, ValueError, TypeError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, ensure_ascii=True, indent=2))
    return int(bool(result["review_count"]))


if __name__ == "__main__":
    raise SystemExit(main())
