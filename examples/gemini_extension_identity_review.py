"""Read-only selected Gemini extension manifest identity acceptance."""
import argparse
import json
import re
import stat
from pathlib import Path

from packreceipt.core import ReceiptError, is_link, validate_path

NAME = re.compile(r"[A-Za-z0-9-]+\Z")
LIMIT = 128 * 1024


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ReceiptError("Repeated JSON key")
        result[key] = value
    return result


def load(path):
    with path.open("rb") as stream:
        raw = stream.read(LIMIT + 1)
    if len(raw) > LIMIT:
        raise ReceiptError("JSON input exceeds 128 KiB")
    return json.loads(raw.decode("utf-8"), object_pairs_hook=unique)


def safe_regular(root, relative):
    current = root
    parts = relative.split("/")
    try:
        for i, part in enumerate(parts):
            current = current / part
            info = current.lstat()
            if is_link(info):
                raise ReceiptError("Linked path unsupported")
            if i < len(parts) - 1 and not stat.S_ISDIR(info.st_mode):
                raise ReceiptError("Non-directory ancestor")
    except FileNotFoundError:
        return None
    if not stat.S_ISREG(info.st_mode):
        raise ReceiptError("Ordinary manifest required")
    return current


def valid_name(value):
    return isinstance(value, str) and 1 <= len(value) <= 256 and bool(NAME.fullmatch(value))


def valid_version(value):
    # Exact declared string, not a SemVer or installation compatibility check.
    return isinstance(value, str) and 1 <= len(value) <= 128 and value.isprintable()


def review(root, contract):
    if not isinstance(contract, list) or not 1 <= len(contract) <= 256:
        raise ReceiptError("Expected 1–256 independently approved extensions")
    root = root.absolute()
    for parent in (*root.parents, root):
        info = parent.lstat()
        if is_link(info) or not stat.S_ISDIR(info.st_mode):
            raise ReceiptError("Ordinary root directory without links required")
    seen_paths, seen_names = set(), set()
    declared = []
    for row in contract:
        if not isinstance(row, dict) or set(row) != {"directory", "name", "version"}:
            raise ReceiptError("Expected directory, name and version")
        path = validate_path(row["directory"])
        name, version = row["name"], row["version"]
        if not valid_name(name) or not valid_version(version) or path in seen_paths or name in seen_names:
            raise ReceiptError("Expected distinct directories and valid distinct approved names")
        seen_paths.add(path)
        seen_names.add(name)
        declared.append((path, name, version))
    results, identities = [], {}
    for relative, expected_name, expected_version in declared:
        path = safe_regular(root, relative + "/gemini-extension.json")
        fields = []
        if path is None:
            fields.append("missing_manifest")
        else:
            data = load(path)
            if not isinstance(data, dict):
                raise ReceiptError("Expected manifest object")
            name, version = data.get("name"), data.get("version")
            if not valid_name(name):
                fields.append("invalid_name")
            else:
                identities.setdefault(name, []).append(relative)
                if name != expected_name:
                    fields.append("name_mismatch")
            if not valid_version(version) or version != expected_version:
                fields.append("version_mismatch")
        results.append({"directory": relative, "differences": fields})
    duplicates = sorted(sorted(paths) for paths in identities.values() if len(paths) > 1)
    return {"scope": "declared_literal_extension_name_version_roster",
            "matches": not duplicates and not any(row["differences"] for row in results),
            "results": results, "duplicate_identity_groups": duplicates}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("contract", type=Path)
    a = p.parse_args()
    try:
        r = review(a.root, load(a.contract))
    except (OSError, ValueError, TypeError, RecursionError) as exc:
        p.exit(2, "extension identity evidence unavailable\n")
    print(json.dumps(r, ensure_ascii=True, sort_keys=True))
    return int(not r["matches"])


if __name__ == "__main__":
    raise SystemExit(main())
