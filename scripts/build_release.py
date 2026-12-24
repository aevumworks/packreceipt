"""Build a dependency-free zipapp and a source/example bundle."""

import hashlib
import runpy
from pathlib import Path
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


def included_files(folder):
    return sorted((p for p in folder.rglob("*")
                   if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc"),
                  key=lambda p: p.as_posix())


def main():
    dist = ROOT / "dist"
    dist.mkdir(exist_ok=True)
    app = dist / f"packreceipt-{VERSION}.pyz"
    with zipfile.ZipFile(app, "w") as archive:
        add_member(archive, "__main__.py", ENTRYPOINT)
        for path in included_files(ROOT / "packreceipt"):
            add_member(archive, path.relative_to(ROOT).as_posix(), path.read_bytes())
    bundle = dist / f"packreceipt-{VERSION}.zip"
    included = [ROOT / "README.md", ROOT / "README.zh-CN.md", ROOT / "LICENSE", ROOT / "CHANGELOG.md", ROOT / "pyproject.toml"]
    for folder in ("packreceipt", "scripts", "tests", "examples", "docs"):
        included.extend(included_files(ROOT / folder))
    with zipfile.ZipFile(bundle, "w") as archive:
        add_member(archive, f"packreceipt-{VERSION}/{app.name}", app.read_bytes())
        for path in sorted(included, key=lambda p: p.relative_to(ROOT).as_posix()):
            add_member(archive, f"packreceipt-{VERSION}/{path.relative_to(ROOT).as_posix()}",
                       path.read_bytes())
    checksums = "\n".join(f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.name}" for path in (app, bundle)) + "\n"
    (dist / "SHA256SUMS.txt").write_bytes(checksums.encode("utf-8"))
    print(checksums, end="")


if __name__ == "__main__":
    main()
