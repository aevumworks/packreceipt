"""Review declared POSIX owner-executable files, without running or changing them."""
import argparse
import json
import os
from pathlib import Path
import stat

from packreceipt.core import ReceiptError, is_link, validate_path


def review(root, expected):
    if os.name != "posix":
        raise ReceiptError("POSIX mode-bit review is unavailable on this host")
    if not isinstance(expected, list) or not expected:
        raise ReceiptError("Expected a nonempty array of relative file paths")
    paths = [validate_path(p) for p in expected]
    if len(set(paths)) != len(paths):
        raise ReceiptError("Expected unique relative paths")
    root = root.absolute()
    for parent in (*root.parents, root):
        info = parent.lstat()
        if is_link(info) or not stat.S_ISDIR(info.st_mode):
            raise ReceiptError("Expected a regular directory without linked ancestors")
    results = []
    for relative in paths:
        parts = relative.split("/")
        current = root
        try:
            for i, part in enumerate(parts):
                current = current / part
                info = current.lstat()
                if is_link(info):
                    raise ReceiptError(f"Linked paths are unsupported: {relative!r}")
                if i < len(parts) - 1 and not stat.S_ISDIR(info.st_mode):
                    raise ReceiptError(f"Non-directory parent: {relative!r}")
            if not stat.S_ISREG(info.st_mode):
                raise ReceiptError(f"Expected a regular file: {relative!r}")
        except FileNotFoundError:
            results.append({"path": relative, "status": "missing"})
            continue
        results.append({
            "path": relative,
            "status": "owner_executable" if info.st_mode & stat.S_IXUSR else "missing_owner_execute_bit",
        })
    return {"kind": "posix_owner_execute_bit_review",
            "checked": len(results),
            "review_count": sum(x["status"] != "owner_executable" for x in results),
            "files": results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("expected", type=Path, help="JSON array of expected owner-executable files")
    args = parser.parse_args()
    try:
        result = review(args.folder, json.loads(args.expected.read_text(encoding="utf-8")))
    except (OSError, ValueError, TypeError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return int(bool(result["review_count"]))


if __name__ == "__main__":
    raise SystemExit(main())
