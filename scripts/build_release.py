"""Build a dependency-free zipapp and a source/example bundle."""

import argparse
import hashlib
import runpy
from pathlib import Path, PurePosixPath
import zipfile

ROOT = Path(__file__).resolve().parents[1]
VERSION = runpy.run_path(str(ROOT / "packreceipt" / "__init__.py"))["__version__"]
ENTRYPOINT = b"from packreceipt.__main__ import main\nraise SystemExit(main())\n"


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
    required = {"RELEASE-FILES.txt", "README.md", "README.zh-CN.md", "LICENSE",
                "CHANGELOG.md", "pyproject.toml", "packreceipt/__init__.py",
                "packreceipt/__main__.py", "packreceipt/core.py", "packreceipt/gguf_header_review.py", "packreceipt/gguf_shard_review.py", "packreceipt/generation_stop_review.py", "packreceipt/gltf_triangle_review.py", "packreceipt/npm_export_review.py",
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
