"""Review independently required resources in one trusted wheel, without extracting."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import stat
import sys
import zipfile


def unique_object(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError("duplicate contract key")
        obj[key] = value
    return obj


def validate(contract):
    if not isinstance(contract, dict) or not 1 <= len(contract) <= 500:
        raise ValueError("declare 1–500 required resource paths")
    for name, digest in contract.items():
        rel = PurePosixPath(name)
        if (not rel.parts or rel.is_absolute() or name != rel.as_posix()
                or ".." in rel.parts or "\\" in name):
            raise ValueError("required names must be canonical relative paths")
        if digest is not None and (not isinstance(digest, str) or not re.fullmatch("[0-9a-f]{64}", digest)):
            raise ValueError("resource hash must be lowercase SHA-256 or null")


def review(path, contract):
    validate(contract)
    results = {}
    total = 0
    with zipfile.ZipFile(path) as archive:
        index = {}
        if len(archive.infolist()) > 100_000:
            raise ValueError("member count budget exceeded")
        for member in archive.infolist():
            if member.filename in contract:
                index.setdefault(member.filename, []).append(member)
        for name, digest in contract.items():
            matches = index.get(name, [])
            if not matches:
                results[name] = "missing"
                continue
            if len(matches) != 1:
                results[name] = "ambiguous"
                continue
            info = matches[0]
            mode = stat.S_IFMT(info.external_attr >> 16)
            if info.is_dir() or mode not in (0, stat.S_IFREG):
                results[name] = "not_regular"
                continue
            total += info.file_size
            if info.file_size > 16 * 1024 * 1024 or total > 64 * 1024 * 1024:
                raise ValueError("resource byte budget exceeded")
            with archive.open(info) as stream:
                data = stream.read(info.file_size + 1)
            if len(data) != info.file_size:
                raise ValueError("resource length inconsistent")
            if not data:
                results[name] = "empty"
            elif digest is not None and hashlib.sha256(data).hexdigest() != digest:
                results[name] = "hash_mismatch"
            else:
                results[name] = "matched"
    return {"matched": all(v == "matched" for v in results.values()), "resources": results}


def main(argv=None, *, require_pin=False):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wheel", type=Path)
    parser.add_argument("contract", type=Path, help="JSON object mapping required resource paths to SHA-256 or null")
    parser.add_argument("--require-contract-sha256", required=require_pin)
    args = parser.parse_args(argv)
    try:
        with args.contract.open("rb") as f:
            raw = f.read(65_537)
        if len(raw) > 65_536:
            raise ValueError("resource contract exceeds byte budget")
        if args.require_contract_sha256 is not None and hashlib.sha256(raw).hexdigest() != args.require_contract_sha256:
            raise ValueError("resource contract SHA-256 mismatch")
        report = review(args.wheel, json.loads(raw.decode("utf-8"), object_pairs_hook=unique_object))
    except (OSError, UnicodeError, ValueError, zipfile.BadZipFile, RuntimeError, NotImplementedError) as exc:
        print(f"review unavailable: {type(exc).__name__}", file=sys.stderr)
        return 2
    print(json.dumps(report, sort_keys=True))
    return 0 if report["matched"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
