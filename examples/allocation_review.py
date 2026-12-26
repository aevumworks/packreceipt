"""Review declared local Linux file allocation budgets without reading payloads."""
import argparse
import json
from pathlib import Path
import stat
import sys

from packreceipt.core import ReceiptError, is_link, unique_json_object, validate_path


def review(root, expected):
    if not sys.platform.startswith("linux"):
        raise ReceiptError("Linux st_blocks review is unavailable on this host")
    if not isinstance(expected, list) or not 1 <= len(expected) <= 500:
        raise ReceiptError("Expected 1–500 declared files")
    budgets = {}
    for row in expected:
        if not isinstance(row, dict) or set(row) != {"path", "max_allocated_bytes"}:
            raise ReceiptError("Expected path and max_allocated_bytes")
        path = validate_path(row["path"])
        limit = row["max_allocated_bytes"]
        if path in budgets or type(limit) is not int or not 0 <= limit < 2**63:
            raise ReceiptError("Expected unique paths and nonnegative integer budgets")
        budgets[path] = limit

    root = root.absolute()
    for parent in (*root.parents, root):
        info = parent.lstat()
        if is_link(info) or not stat.S_ISDIR(info.st_mode):
            raise ReceiptError("Expected a regular directory without linked ancestors")

    rows = []
    for path, limit in sorted(budgets.items()):
        current = root
        parts = path.split("/")
        try:
            for index, part in enumerate(parts):
                current = current / part
                info = current.lstat()
                if is_link(info):
                    raise ReceiptError("Linked path unsupported")
                if index < len(parts) - 1 and not stat.S_ISDIR(info.st_mode):
                    raise ReceiptError("Expected directory parent")
        except FileNotFoundError:
            rows.append({"path": path, "max_allocated_bytes": limit,
                         "status": "missing", "logical_bytes": None,
                         "reported_allocated_bytes": None})
            continue
        blocks = getattr(info, "st_blocks", None)
        if not stat.S_ISREG(info.st_mode) or type(blocks) is not int or blocks < 0:
            raise ReceiptError("Expected ordinary file with available block count")
        allocated = blocks * 512
        rows.append({"path": path, "max_allocated_bytes": limit,
                     "logical_bytes": info.st_size, "reported_allocated_bytes": allocated,
                     "status": "match" if allocated <= limit else "over_budget"})
    return {"kind": "linux_reported_file_allocation_review",
            "review_count": sum(row["status"] != "match" for row in rows), "files": rows}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("expected", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.expected.stat().st_size > 1024 * 1024:
            raise ReceiptError("Contract exceeds 1 MiB")
        result = review(args.folder, json.loads(args.expected.read_text(encoding="utf-8"),
                                              object_pairs_hook=unique_json_object))
    except (OSError, ValueError, TypeError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2, ensure_ascii=True))
    return int(bool(result["review_count"]))


if __name__ == "__main__":
    raise SystemExit(main())
