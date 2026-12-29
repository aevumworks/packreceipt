"""Check declared hard-link groups and link counts on a settled POSIX filesystem."""
import argparse
import json
import os
from pathlib import Path
import stat

from packreceipt.core import ReceiptError, is_link, validate_path


def file_info(root, relative):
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
    if not stat.S_ISREG(info.st_mode) or not info.st_ino or info.st_nlink < 1:
        raise ReceiptError("Ordinary file identity and link count required")
    return (info.st_dev, info.st_ino), info.st_nlink


def review(root, groups, *, closed=False):
    if os.name != "posix":
        raise ReceiptError("POSIX file identity unavailable")
    if not isinstance(groups, list) or not groups or len(groups) > 10000:
        raise ReceiptError("Expected 1–10000 nonempty path groups")
    paths = {}
    for i, group in enumerate(groups):
        if not isinstance(group, list) or not group:
            raise ReceiptError("Expected a nonempty path array")
        for path in group:
            path = validate_path(path)
            if path in paths or len(paths) >= 10000:
                raise ReceiptError("Repeated path or path limit exceeded")
            paths[path] = i
    root = root.absolute()
    for parent in (*root.parents, root):
        info = parent.lstat()
        if is_link(info) or not stat.S_ISDIR(info.st_mode):
            raise ReceiptError("Ordinary directory without linked ancestors required")
    observed = {}
    expected_objects = [set() for _ in groups]
    missing = []
    for path, group in paths.items():
        info = file_info(root, path)
        if info is None:
            missing.append(path)
            continue
        key, count = info
        bucket = observed.setdefault(key, {"paths": [], "groups": set(), "count": count})
        if count != bucket["count"]:
            raise ReceiptError("Reported link count changed during review")
        bucket["paths"].append(path)
        bucket["groups"].add(group)
        expected_objects[group].add(key)
    split = [i for i, keys in enumerate(expected_objects) if len(keys) > 1]
    merged = []
    extra = []
    for bucket in observed.values():
        count = bucket["count"] - len(bucket["paths"])
        if count < 0:
            raise ReceiptError("Inconsistent reported link count")
        if len(bucket["groups"]) > 1:
            merged.append(sorted(bucket["paths"]))
        if count:
            extra.append({"paths": sorted(bucket["paths"]), "unlisted_link_count": count})
    return {
        "kind": "posix_file_link_group_review", "closed": closed,
        "declared_paths": len(paths), "declared_groups": len(groups),
        "observed_groups": len(observed), "missing_paths": sorted(missing),
        "split_group_indices": split, "merged_path_groups": sorted(merged),
        "unlisted_links": sorted(extra, key=lambda x: x["paths"]),
        "matched": not bool(missing or split or merged or (closed and extra)),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("groups", type=Path)
    parser.add_argument("--closed", action="store_true")
    args = parser.parse_args()
    try:
        if args.groups.stat().st_size > 2 * 1024 * 1024:
            raise ReceiptError("Path group input exceeds 2 MiB")
        result = review(args.root, json.loads(args.groups.read_text(encoding="utf-8")),
                        closed=args.closed)
    except (ValueError, OSError, TypeError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, ensure_ascii=True, indent=2))
    return int(not result["matched"])


if __name__ == "__main__":
    raise SystemExit(main())
