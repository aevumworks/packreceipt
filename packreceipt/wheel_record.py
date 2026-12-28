"""Review exact member coverage and SHA-2 RECORD rows of a trusted unsigned wheel."""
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
SUPPORTED_HASHES = {"sha256", "sha384", "sha512"}


def review(archive, *, max_member=MAX_MEMBER):
    if type(max_member)!=int or not 1<=max_member<=MAX_BYTES:
        raise ValueError("individual member budget out of bounds")
    infos = archive.infolist()
    if len(infos) > MAX_FILES or sum(i.file_size for i in infos) > MAX_BYTES:
        raise ValueError("wheel review budget exceeded")
    files = {}
    directories = set()
    paths = set()
    for info in infos:
        name = info.filename
        mode = stat.S_IFMT(info.external_attr >> 16) if info.create_system == 3 else 0
        is_dir = info.is_dir()
        logical = name[:-1] if is_dir else name
        rel = PurePosixPath(logical)
        if (not logical or logical == "." or len(logical)>4096 or len(rel.parts)>128
                or name != info.orig_filename
                or logical in paths or logical != rel.as_posix() or rel.is_absolute()
                or ".." in rel.parts or "\\" in logical or ":" in logical
                or info.flag_bits & 1 or info.file_size > max_member):
            raise ValueError("unsupported, oversized or ambiguous wheel member")
        paths.add(logical)
        if is_dir:
            if mode not in (0, stat.S_IFDIR) or info.file_size or info.CRC:
                raise ValueError("nonempty or non-directory ZIP directory member")
            # Check actual empty data/CRC too, not just central directory claims.
            if archive.read(info) != b"":
                raise ValueError("nonempty ZIP directory member")
            directories.add(logical)
        else:
            if mode not in (0, stat.S_IFREG):
                raise ValueError("unsupported wheel member type")
            files[logical] = info
    # Refuse file/parent collisions, including implicit directories.
    for path in paths:
        if any(parent.as_posix() in files for parent in PurePosixPath(path).parents):
            raise ValueError("wheel file conflicts with directory ancestry")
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
            algorithm, sep, _ = rows[name][0].partition("=")
            supported = sep == "=" and algorithm in SUPPORTED_HASHES
            digest = hashlib.new(algorithm) if supported else hashlib.sha256()
            length = 0
            with archive.open(files[name]) as stream:
                while chunk := stream.read(1024 * 1024):
                    digest.update(chunk)
                    length += len(chunk)
                    if length > files[name].file_size:
                        raise ValueError("wheel member length inconsistent")
            expected = algorithm + "=" + base64.urlsafe_b64encode(digest.digest()).decode("ascii").rstrip("=")
            if not supported or rows[name][0] != expected:
                issues.append({"path": name, "status": "wrong_or_unsupported_hash"})
            if rows[name][1] != str(length):
                issues.append({"path": name, "status": "wrong_size"})
    return {"matched": not issues, "archive_members": len(files),
            "directory_entries": len(directories),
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
