"""Read-only reconciliation of a frozen first packet and a separate supplement."""
import argparse
import hashlib
import json
from pathlib import Path
import re
from collections import defaultdict

from packreceipt.core import ReceiptError, compare, scan, validate_manifest, validate_path


def _object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ReceiptError("Duplicate JSON object member: " + key)
        result[key] = value
    return result


def _load(data):
    return json.loads(data.decode("utf-8-sig"), object_pairs_hook=_object)


def _text(value):
    if not isinstance(value, str) or not value.strip():
        raise ReceiptError("Expected a nonblank string.")
    value.encode("utf-8")
    return value


def _digest(value):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{64}", value):
        raise ReceiptError("Expected a lowercase SHA-256 digest.")
    return value


def register(value, receipt_digest, approved):
    if not isinstance(value, dict) or value.get("first_receipt_sha256") != receipt_digest:
        raise ReceiptError("Register is not bound to the supplied first receipt.")
    scope = _text(value.get("scope"))
    rows = value.get("rows")
    if not isinstance(rows, list):
        raise ReceiptError("Register rows must be a list.")
    result = defaultdict(list)
    paths = set()
    for row in rows:
        if not isinstance(row, dict):
            raise ReceiptError("Register row must be an object.")
        doc_id, revision = _text(row.get("id")), _text(row.get("revision"))
        if approved:
            if doc_id in result:
                raise ReceiptError("Approved register contains a repeated document ID.")
            result[doc_id].append({"revision": revision, "sha256": _digest(row.get("sha256"))})
        else:
            path = validate_path(row.get("path"))
            if path in paths:
                raise ReceiptError("Observed register maps one file to multiple entries.")
            paths.add(path)
            result[doc_id].append({"revision": revision, "path": path})
    return scope, result, paths


def audit(first_receipt, first_folder, approved_register, observed_register, supplement_folder):
    first_root, supplement_root = Path(first_folder), Path(supplement_folder)
    a, b = first_root.resolve(), supplement_root.resolve()
    if a == b or a in b.parents or b in a.parents:
        raise ReceiptError("First and supplement folders must be separate, non-nested roots.")
    receipt_bytes = Path(first_receipt).read_bytes()
    digest = hashlib.sha256(receipt_bytes).hexdigest()
    first_saved = validate_manifest(_load(receipt_bytes))
    scope, wanted, _ = register(_load(Path(approved_register).read_bytes()), digest, True)
    observed_scope, observed, paths = register(
        _load(Path(observed_register).read_bytes()), digest, False
    )
    if scope != observed_scope:
        raise ReceiptError("Register scopes differ.")
    first_review = compare(first_saved, scan(first_root, "first"), "verify")
    files = {f["path"]: f for f in scan(supplement_root, "supplement")["files"]}
    missing = sorted(wanted.keys() - observed.keys())
    unexpected = sorted(observed.keys() - wanted.keys())
    duplicate = sorted(doc for doc, rows in observed.items() if len(rows) > 1)
    wrong_revision, wrong_bytes = [], []
    for doc in sorted(wanted.keys() & observed.keys()):
        if len(observed[doc]) != 1:
            continue
        expected, actual = wanted[doc][0], observed[doc][0]
        if expected["revision"] != actual["revision"]:
            wrong_revision.append(doc)
        if actual["path"] in files and expected["sha256"] != files[actual["path"]]["sha256"]:
            wrong_bytes.append(doc)
    missing_files = sorted(paths - files.keys())
    unlisted_files = sorted(files.keys() - paths)
    checks = dict(
        missing_ids=missing, unexpected_ids=unexpected, duplicate_ids=duplicate,
        wrong_revision_ids=wrong_revision, wrong_bytes_ids=wrong_bytes,
        missing_files=missing_files, unlisted_files=unlisted_files,
    )
    return dict(
        scope=scope, first_matches=first_review["matches"], first_counts=first_review["counts"],
        approved_rows=sum(map(len, wanted.values())), observed_rows=sum(map(len, observed.values())),
        supplement_files=len(files), **checks,
        matches=first_review["matches"] and not any(checks.values()),
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for arg in ("first_receipt", "first_folder", "approved_register",
                "observed_register", "supplement_folder"):
        p.add_argument(arg, type=Path)
    args = p.parse_args()
    try:
        result = audit(**vars(args))
    except (OSError, ValueError, UnicodeError) as exc:
        p.exit(2, f"Cannot reconcile: {exc}\n")
    print(json.dumps(result, ensure_ascii=True, indent=2))
    return int(not result["matches"])


if __name__ == "__main__":
    raise SystemExit(main())
