"""Review exact member coverage and SHA-256 RECORD rows of a trusted unsigned wheel."""
import argparse
import base64
import csv
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import stat
import zipfile
import zlib

MAX_MEMBER = 32 * 1024 * 1024
MAX_BYTES = 128 * 1024 * 1024
MAX_FILES = 10000


def review(archive):
    infos = archive.infolist()
    if len(infos) > MAX_FILES or sum(i.file_size for i in infos) > MAX_BYTES:
        raise ValueError("wheel review budget exceeded")
    files = {}
    for info in infos:
        name = info.filename
        mode = stat.S_IFMT(info.external_attr >> 16) if info.create_system == 3 else 0
        if (not name or name != info.orig_filename or name in files
                or name != PurePosixPath(name).as_posix() or name.startswith("/")
                or ".." in PurePosixPath(name).parts or "\\" in name
                or info.is_dir() or info.flag_bits & 1 or mode not in (0, stat.S_IFREG)
                or info.file_size > MAX_MEMBER):
            raise ValueError("unsupported, oversized or ambiguous wheel member")
        files[name] = info
    records = [name for name in files if name.endswith(".dist-info/RECORD")]
    if len(records) != 1 or any(name.endswith((".dist-info/RECORD.jws", ".dist-info/RECORD.p7s"))
                               for name in files):
        raise ValueError("expected one unsigned wheel RECORD")
    record = records[0]
    if files[record].file_size > 2 * 1024 * 1024:
        raise ValueError("RECORD byte budget exceeded")
    rows = {}
    issues = []
    with archive.open(files[record]) as raw:
        with io.TextIOWrapper(raw, encoding="utf-8", newline="") as stream:
            for ordinal, row in enumerate(csv.reader(stream, strict=True), 1):
                if len(row) != 3 or ordinal > MAX_FILES:
                    raise ValueError("unsupported RECORD row or row budget exceeded")
                name, digest, size = row
                if name in rows:
                    issues.append({"path": name, "status": "duplicate_record"})
                else:
                    rows[name] = (digest, size)
    for name in sorted(files.keys() | rows.keys()):
        if name not in files:
            issues.append({"path": name, "status": "not_in_archive"})
        elif name not in rows:
            issues.append({"path": name, "status": "not_in_record"})
        elif name == record:
            if rows[name] != ("", ""):
                issues.append({"path": name, "status": "invalid_self_record"})
        else:
            digest = hashlib.sha256()
            length = 0
            with archive.open(files[name]) as stream:
                while chunk := stream.read(1024 * 1024):
                    digest.update(chunk)
                    length += len(chunk)
                    if length > files[name].file_size:
                        raise ValueError("wheel member length inconsistent")
            expected = "sha256=" + base64.urlsafe_b64encode(digest.digest()).decode("ascii").rstrip("=")
            if rows[name][0] != expected:
                issues.append({"path": name, "status": "wrong_or_unsupported_hash"})
            if rows[name][1] != str(length):
                issues.append({"path": name, "status": "wrong_size"})
    return {"matched": not issues, "archive_members": len(files),
            "distinct_record_rows": len(rows), "issues": issues}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wheel", type=Path)
    args = parser.parse_args()
    try:
        if args.wheel.stat().st_size > MAX_BYTES:
            raise ValueError("wheel review budget exceeded")
        with zipfile.ZipFile(args.wheel) as archive:
            result = review(archive)
    except (OSError, ValueError, RuntimeError, csv.Error, zipfile.BadZipFile,
            NotImplementedError, zlib.error, EOFError) as exc:
        parser.exit(2, f"Wheel RECORD review unavailable: {type(exc).__name__}\n")
    print(json.dumps(result, ensure_ascii=True))
    return int(not result["matched"])


if __name__ == "__main__":
    raise SystemExit(main())
