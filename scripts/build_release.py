"""Build a dependency-free zipapp and a source/example bundle."""

import argparse
import hashlib
import runpy
from pathlib import Path, PurePosixPath
import zipfile

ROOT = Path(__file__).resolve().parents[1]
VERSION = runpy.run_path(str(ROOT / "packreceipt" / "__init__.py"))["__version__"]
ENTRYPOINT = b"from packreceipt.__main__ import main\nraise SystemExit(main())\n"


def review_wheel_identity(archive, filename):
    """Exact PackReceipt identity, independently derived from approved source."""
    stem = f"packreceipt-{VERSION}"
    prefix = stem + ".dist-info/"
    member = prefix + "METADATA"
    names = archive.namelist()
    roster_matches = ([n for n in names if n.endswith(".dist-info/METADATA")] == [member]
                      and [n for n in names if n.endswith(".dist-info/RECORD")] == [prefix + "RECORD"]
                      and all(n.startswith(prefix) for n in names if ".dist-info/" in n))
    fields = {b"name": [], b"version": []}
    if roster_matches:
        if archive.getinfo(member).file_size > 128 * 1024:
            raise ValueError("wheel identity metadata budget")
        prior = None
        for line in archive.read(member).split(b"\n"):
            if line.endswith(b"\r"):
                line = line[:-1]
            if not line:
                break
            if b"\r" in line or b"\0" in line:
                raise ValueError("invalid wheel identity metadata")
            if line.startswith((b" ", b"\t")):
                if prior in fields:
                    raise ValueError("folded wheel identity field")
                continue
            field, sep, value = line.partition(b":")
            if not sep:
                raise ValueError("malformed wheel identity header")
            prior = field.lower()
            if prior in fields:
                fields[prior].append(value.strip(b" \t"))
    matches = {
        "filename_matches": filename == stem + "-py3-none-any.whl",
        "dist_info_roster_matches": roster_matches,
        "metadata_name_matches": fields[b"name"] == [b"packreceipt"],
        "metadata_version_matches": fields[b"version"] == [VERSION.encode("ascii")],
    }
    return {"scope": "exact_packreceipt_release_identity",
            "approved_version": VERSION, "matched": all(matches.values()), **matches}


def add_member(archive, name, data):
    # ZIP metadata otherwise depends on wall time, checkout mtime and host mode.
    info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
    info.create_system = 3
    info.external_attr = 0o100644 << 16
    archive.writestr(info, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)


def release_files():
    """Read only the explicitly reviewed asset paths, never walk local data."""
    manifest = ROOT / "RELEASE-FILES.txt"
    if manifest.is_symlink() or not manifest.is_file():
        raise ValueError("missing ordinary release manifest")
    names = manifest.read_text(encoding="utf-8").splitlines()
    if not names or len(names) != len(set(names)) or names != sorted(names):
        raise ValueError("expected sorted unique release paths")
    required = {"RELEASE-FILES.txt", "README.md", "README.zh-CN.md", "REFERENCE.md", "REFERENCE.zh-CN.md", "LICENSE",
                "CHANGELOG.md", "pyproject.toml", "packreceipt/__init__.py",
                "packreceipt/__main__.py", "packreceipt/core.py", "packreceipt/gguf_header_review.py", "packreceipt/gguf_shard_review.py", "packreceipt/generation_stop_review.py", "packreceipt/gltf_triangle_review.py", "packreceipt/npm_export_review.py", "packreceipt/npm_bin_review.py", "packreceipt/npm_bin_lock_review.py",
                "packreceipt/pip_plan_review.py", "packreceipt/local_lock_review.py", "packreceipt/portability.py", "packreceipt/report.py", "packreceipt/sqlite_fk_review.py",
                "packreceipt/wheel_record.py", "packreceipt/wheel_tag_review.py",
                "packreceipt/wheel_entrypoint_review.py", "packreceipt/wheel_review.py",
                "packreceipt/wheel_dependency_review.py", "scripts/release_dependency_contract.json",
                "packreceipt/report.css", "packreceipt/report.js"}
    if not required <= set(names):
        raise ValueError("release manifest omits required paths")
    ret = []
    for name in names:
        rel = PurePosixPath(name)
        if (rel.is_absolute() or rel.as_posix() != name or
                "\\" in name or ":" in name or not rel.parts or ".." in rel.parts
                or (len(rel.parts) == 1 and name not in required)
                or (len(rel.parts) > 1 and rel.parts[0] not in {"packreceipt", "scripts", "tests", "examples", "docs"})):
            raise ValueError("invalid release path")
        path = ROOT.joinpath(*rel.parts)
        if not path.is_file() or any(p.is_symlink() for p in [path, *path.parents]
                                     if p != ROOT and ROOT in p.parents):
            raise ValueError("missing or linked release path: " + name)
        ret.append(path)
    return ret


def build(dist):
    included = release_files()
    # A build attempt owns a new directory and never overwrites prior assets.
    # Do not resolve the final path: mkdir must refuse existing links, too.
    dist = Path(dist)
    dist.mkdir(exist_ok=False)
    app = dist / f"packreceipt-{VERSION}.pyz"
    with zipfile.ZipFile(app, "x") as archive:
        add_member(archive, "__main__.py", ENTRYPOINT)
        for path in included:
            if path.relative_to(ROOT).parts[0] != "packreceipt":
                continue
            add_member(archive, path.relative_to(ROOT).as_posix(), path.read_bytes())
    bundle = dist / f"packreceipt-{VERSION}.zip"
    with zipfile.ZipFile(bundle, "x") as archive:
        add_member(archive, f"packreceipt-{VERSION}/{app.name}", app.read_bytes())
        for path in sorted(included, key=lambda p: p.relative_to(ROOT).as_posix()):
            add_member(archive, f"packreceipt-{VERSION}/{path.relative_to(ROOT).as_posix()}",
                       path.read_bytes())
    checksums = "\n".join(f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.name}" for path in (app, bundle)) + "\n"
    with (dist / "SHA256SUMS.txt").open("xb") as stream:
        stream.write(checksums.encode("utf-8"))
    print(checksums, end="")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, default=ROOT / "dist",
                        help="new output directory; existing paths are refused")
    args = parser.parse_args(argv)
    try:
        build(args.out_dir)
    except (OSError, ValueError, zipfile.BadZipFile) as exc:
        parser.exit(2, f"Release build unavailable: {exc}\n")


if __name__ == "__main__":
    main()
