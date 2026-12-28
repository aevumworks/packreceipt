"""Compare PackReceipt build artifacts against the explicitly approved source checkout."""
import argparse
import configparser
import csv
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import stat
import zipfile
import zlib

from build_release import ROOT, VERSION, ENTRYPOINT, release_files, review_wheel_identity
from wheel_record import review as review_record, MAX_BYTES, MAX_MEMBER, MAX_FILES
from wheel_entrypoint_review import decode_contract, review_archive as review_entrypoints
from wheel_tag_review import review_archive as review_tags
from packreceipt.wheel_dependency_review import decode_contract as decode_dependencies, review_declarations as review_dependencies


def bounded(path, limit):
    path = Path(path)
    if not path.is_file() or path.stat().st_size > limit:
        raise ValueError("small trusted regular file required")
    with path.open("rb") as stream:
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise ValueError("file byte budget exceeded")
    return data


def archive_index(archive):
    items = archive.infolist()
    if len(items) > MAX_FILES or sum(x.file_size for x in items) > MAX_BYTES:
        raise ValueError("archive budget exceeded")
    result = {}
    for item in items:
        name = item.filename
        mode = stat.S_IFMT(item.external_attr >> 16) if item.create_system == 3 else 0
        rel = PurePosixPath(name)
        if (not name or name != item.orig_filename or name in result
                or name != rel.as_posix() or rel.is_absolute()
                or ".." in rel.parts or "\\" in name or item.is_dir()
                or item.flag_bits & 1 or mode not in (0, stat.S_IFREG)
                or item.file_size > MAX_MEMBER):
            raise ValueError("unsupported or ambiguous archive member")
        result[name] = item
    return result


def compare_members(archive, expected, allowed_metadata_prefix=None):
    entries = archive_index(archive)
    actual = {n for n in entries if not allowed_metadata_prefix or not n.startswith(allowed_metadata_prefix)}
    issues = [{"path": n, "status": "missing"} for n in sorted(expected.keys() - actual)]
    issues += [{"path": n, "status": "unexpected"} for n in sorted(actual - expected.keys())]
    for name in sorted(expected.keys() & actual):
        info = entries[name]
        if info.file_size != len(expected[name]):
            issues.append({"path": name, "status": "size"})
        elif archive.read(info) != expected[name]:
            issues.append({"path": name, "status": "bytes"})
    return {"matched": not issues, "issues": issues}


def review(app, bundle, wheel):
    # Independent approval comes from the trusted checkout's explicit list.
    sources = {}
    remaining = MAX_BYTES
    for path in release_files():
        data = bounded(path, min(MAX_MEMBER, remaining))
        remaining -= len(data)
        sources[path.relative_to(ROOT).as_posix()] = data
    if "scripts/release_console_contract.json" not in sources:
        raise ValueError("approved console-script contract missing from release scope")
    package = {n: data for n, data in sources.items() if n.startswith("packreceipt/")}
    app_data, bundle_data, wheel_data = (bounded(p, MAX_BYTES) for p in (app, bundle, wheel))
    bundle_prefix = f"packreceipt-{VERSION}/"
    expected_bundle = {bundle_prefix + n: data for n, data in sources.items()}
    expected_bundle[bundle_prefix + f"packreceipt-{VERSION}.pyz"] = app_data
    with zipfile.ZipFile(io.BytesIO(app_data)) as archive:
        app_result = compare_members(archive, {"__main__.py": ENTRYPOINT, **package})
    with zipfile.ZipFile(io.BytesIO(bundle_data)) as archive:
        bundle_result = compare_members(archive, expected_bundle)
    with zipfile.ZipFile(io.BytesIO(wheel_data)) as archive:
        wheel_record = review_record(archive)
        wheel_result = compare_members(archive, package, f"packreceipt-{VERSION}.dist-info/")
        wheel_entrypoints = review_entrypoints(archive, decode_contract(sources["scripts/release_console_contract.json"]))
        wheel_tags = review_tags(archive, Path(wheel).name, require_universal=True)
        dependencies, dependency_digest = decode_dependencies(sources["scripts/release_dependency_contract.json"])
        wheel_dependencies = review_dependencies(archive, dependencies, dependency_digest, wheel_record)
        wheel_identity = review_wheel_identity(archive, Path(wheel).name)
    results = {"zipapp": app_result, "source_bundle": bundle_result,
               "wheel_package": wheel_result, "wheel_record": wheel_record,
               "wheel_console_scripts": wheel_entrypoints, "wheel_compatibility": wheel_tags, "wheel_dependencies": wheel_dependencies, "wheel_identity": wheel_identity}
    return {"scope": "packreceipt_release_set_against_approved_checkout",
            "source_version": VERSION, "matched": all(v["matched"] for v in results.values()),
            "artifact_sha256": {n: hashlib.sha256(data).hexdigest() for n, data in
                                zip(("zipapp", "source_bundle", "wheel"), (app_data, bundle_data, wheel_data))},
            "checks": results}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--zipapp", required=True, type=Path)
    p.add_argument("--bundle", required=True, type=Path)
    p.add_argument("--wheel", required=True, type=Path)
    a = p.parse_args(argv)
    try:
        result = review(a.zipapp, a.bundle, a.wheel)
    except (OSError, ValueError, RuntimeError, zipfile.BadZipFile, csv.Error,
            NotImplementedError, zlib.error, EOFError, configparser.Error) as exc:
        p.exit(2, f"Release set review unavailable: {type(exc).__name__}\n")
    print(json.dumps(result, sort_keys=True))
    return int(not result["matched"])


if __name__ == "__main__":
    raise SystemExit(main())
