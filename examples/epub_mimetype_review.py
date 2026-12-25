"""Check the EPUB media-type member of a trusted small delivery archive."""
import argparse
import json
import struct
from pathlib import Path
import zipfile

MIME = b"application/epub+zip"
HEADER = struct.Struct("<4s5H3I2H")


def review(path):
    with Path(path).open("rb") as stream:
        if stream.seek(0, 2) > 64 * 1024 * 1024:
            raise ValueError("archive exceeds 64 MiB review budget")
        stream.seek(0)
        with zipfile.ZipFile(stream) as archive:
            members = archive.infolist()
            if len(members) > 100_000:
                raise ValueError("too many members")
            matches = [member for member in members if member.filename == "mimetype"]
            if not matches:
                return ["missing_mimetype"]
            if len(matches) != 1:
                return ["ambiguous_mimetype"]
            member = matches[0]
            errors = []
            stream.seek(member.header_offset)
            magic, _, flags, method, _, _, _, _, _, name_size, extra_size = HEADER.unpack(
                stream.read(HEADER.size))
            if magic != b"PK\x03\x04" or stream.read(name_size) != b"mimetype":
                raise ValueError("local mimetype header unavailable")
            if member.header_offset != 0:
                errors.append("mimetype_not_first")
            if method != zipfile.ZIP_STORED or member.compress_type != zipfile.ZIP_STORED:
                errors.append("mimetype_not_stored")
            if (flags | member.flag_bits) & 1:
                errors.append("mimetype_encrypted")
            if extra_size or member.extra:
                errors.append("mimetype_extra_field")
            if member.file_size != len(MIME):
                errors.append("mimetype_content_mismatch")
            elif not errors:
                with archive.open(member) as data:
                    if data.read(len(MIME) + 1) != MIME:
                        errors.append("mimetype_content_mismatch")
            return errors


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("epub", type=Path)
    args = parser.parse_args(argv)
    try:
        errors = review(args.epub)
    except (OSError, ValueError, struct.error, zipfile.BadZipFile, RuntimeError):
        print(json.dumps({"matched": None, "status": "review_unavailable"}))
        return 2
    print(json.dumps({"matched": not errors, "issues": errors}))
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(main())
