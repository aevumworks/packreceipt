"""Compare a trusted local ZIP's ordinary file members to an approved PackReceipt manifest."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import stat
import struct
from zipfile import BadZipFile, ZipFile
from zlib import error as CompressionError

from packreceipt.core import ReceiptError, file_stamp, load_manifest, validate_manifest, validate_path

MAX_FILES = 10000
MAX_BYTES = 256 * 1024 * 1024
MAX_MEMBER = 64 * 1024 * 1024
MAX_NAME_METADATA = 16 * 1024 * 1024
UNICODE_PATH_EXTRA = 0x7075


def check_extra_fields(extra):
    """Refuse alternate path declarations without choosing a filename."""
    pos=0
    while pos<len(extra):
        if len(extra)-pos<4:
            raise ReceiptError("unsupported trailing ZIP extra-field bytes")
        kind,length=struct.unpack_from("<HH",extra,pos)
        pos+=4
        if length>len(extra)-pos:
            raise ReceiptError("truncated ZIP extra field")
        if kind==UNICODE_PATH_EXTRA:
            raise ReceiptError("unsupported ZIP Unicode alternate path declaration (0x7075)")
        pos+=length


def local_name_extra(archive,info):
    # ZipInfo.extra is central-directory metadata only. Check the
    # corresponding local-header extra independently, without extraction.
    stream=archive.fp
    if stream is None or info.header_offset<0:
        raise ReceiptError("local ZIP header unavailable")
    here=stream.tell()
    try:
        stream.seek(info.header_offset)
        header=stream.read(30)
        if len(header)!=30 or header[:4]!=b"PK\x03\x04":
            raise ReceiptError("invalid local ZIP header")
        name_length,extra_length=struct.unpack_from("<HH",header,26)
        if len(stream.read(name_length))!=name_length:
            raise ReceiptError("truncated local ZIP name")
        extra=stream.read(extra_length)
        if len(extra)!=extra_length:
            raise ReceiptError("truncated local ZIP extra metadata")
        return extra
    finally:
        stream.seek(here)


def inventory(archive, strip_prefix=None):
    if strip_prefix is not None:
        validate_path(strip_prefix)
        if "/" in strip_prefix:
            raise ReceiptError("expected one exact ZIP root directory component")
    infos = archive.infolist()
    if len(infos) > MAX_FILES:
        raise ReceiptError("ZIP member count exceeds review budget")
    seen, files, directories = set(), {}, set()
    prefix_seen = False
    metadata_bytes=0
    for info in infos:
        check_extra_fields(info.extra)
        local_extra=local_name_extra(archive,info)
        metadata_bytes+=len(info.extra)+len(local_extra)
        if metadata_bytes>MAX_NAME_METADATA:
            raise ReceiptError("ZIP extra metadata exceeds review budget")
        check_extra_fields(local_extra)
        if info.orig_filename != info.filename or info.flag_bits & 1:
            raise ReceiptError("unsupported member name or encrypted ZIP entry")
        directory = info.is_dir()
        name = validate_path(info.filename[:-1] if directory else info.filename)
        if name in seen:
            raise ReceiptError("duplicate ZIP member identity; comparison is ambiguous")
        seen.add(name)
        kind = stat.S_IFMT(info.external_attr >> 16) if info.create_system == 3 else 0
        if (info.create_system not in (0, 3)
                or kind not in (0, stat.S_IFDIR if directory else stat.S_IFREG)
                or (not directory and info.external_attr & 0x10)
                or (directory and info.file_size != 0)):
            raise ReceiptError("unsupported ZIP member type")
        if strip_prefix is not None:
            if name == strip_prefix and directory:
                prefix_seen = True
                continue
            if not name.startswith(strip_prefix + "/"):
                raise ReceiptError("ZIP member outside declared root directory")
            prefix_seen = True
            name = validate_path(name[len(strip_prefix)+1:])
        if directory:
            directories.add(name)
        else:
            files[name] = info
    if strip_prefix is not None and not prefix_seen:
        raise ReceiptError('declared ZIP root directory is absent')
    for name in files.keys() | directories:
        if any(str(parent) in files for parent in PurePosixPath(name).parents if str(parent) != "."):
            raise ReceiptError("ZIP file/directory identity conflict")
    return files


def compare(manifest, path, *, strip_prefix=None, required_executables=None):
    validate_manifest(manifest)
    expected = {row["path"]: row for row in manifest["files"]}
    executables = set(required_executables or ())
    if not executables <= expected.keys():
        raise ReceiptError("required executable is absent from approved manifest")
    if (len(expected) > MAX_FILES or sum(row["size"] for row in expected.values()) > MAX_BYTES
            or any(row["size"] > MAX_MEMBER for row in expected.values())
            or not path.is_file() or path.stat().st_size > MAX_BYTES):
        raise ReceiptError("manifest or ZIP exceeds review budget")
    before = file_stamp(path.stat())
    issues = []
    checked = 0
    with ZipFile(path) as archive:
        actual = inventory(archive, strip_prefix)
        for name in sorted(expected.keys() | actual.keys()):
            if name not in actual:
                issues.append({"path": name, "status": "missing"})
                continue
            if name not in expected:
                issues.append({"path": name, "status": "unexpected"})
                continue
            info, row = actual[name], expected[name]
            if name in executables:
                mode = info.external_attr >> 16
                if (info.create_system != 3 or stat.S_IFMT(mode) != stat.S_IFREG
                        or not mode & stat.S_IXUSR):
                    issues.append({"path": name, "status": "executable_metadata_missing"})
            if info.file_size != row["size"]:
                issues.append({"path": name, "status": "size_mismatch"})
                continue
            digest = hashlib.sha256()
            length = 0
            # Only read explicitly approved paths, never extra entries.
            # ZipFile validates the entry CRC when fully consuming a stream.
            with archive.open(info, "r") as stream:
                while block := stream.read(1024 * 1024):
                    length += len(block)
                    if length > row["size"]:
                        raise ReceiptError("member length exceeded expected size")
                    digest.update(block)
            if length != row["size"] or digest.hexdigest() != row["sha256"]:
                issues.append({"path": name, "status": "digest_mismatch"})
            checked += 1
    if file_stamp(path.stat()) != before:
        raise ReceiptError("ZIP changed during review")
    result = {"matched": not issues, "expected_files": len(expected), "archive_files": len(actual),
              "members_hashed": checked, "issues": issues}
    if strip_prefix is not None:
        result["stripped_root_prefix"] = strip_prefix
    if required_executables is not None:
        result["required_executables"] = len(executables)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--strip-prefix", help="one exact root directory component; refuse other members")
    parser.add_argument("--require-executable", action="append", help="approved relative path requiring stored Unix owner execute bit; repeat as needed")
    args = parser.parse_args()
    try:
        if args.manifest.stat().st_size > 8 * 1024 * 1024:
            raise ReceiptError("manifest exceeds review budget")
        result = compare(load_manifest(args.manifest), args.archive, strip_prefix=args.strip_prefix, required_executables=args.require_executable)
    except (OSError, ValueError, TypeError, KeyError, BadZipFile, RuntimeError, EOFError, CompressionError) as exc:
        parser.exit(2, f"Unable to review ZIP: {exc}\n")
    print(json.dumps(result))
    return int(not result["matched"])


if __name__ == "__main__":
    raise SystemExit(main())
