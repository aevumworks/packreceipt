"""Build an inspected wheel from only the declared release source files."""
import argparse
import hashlib
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import zipfile

from build_release import ROOT, release_files
from wheel_record import review as review_record


def build(out_dir):
    out_dir=Path(out_dir).resolve()
    if not out_dir.is_dir():raise ValueError("output directory must already exist")
    listed=release_files()
    expected={p.relative_to(ROOT).as_posix() for p in listed
              if p.relative_to(ROOT).parts[0]=="packreceipt"}
    with TemporaryDirectory(prefix="packreceipt-wheel-") as td:
        base=Path(td);source=base/"source";source.mkdir()
        dist=base/"dist";dist.mkdir()
        # Only approved source files enter this disposable build directory.
        for path in listed:
            dest=source/path.relative_to(ROOT)
            dest.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(path,dest)
        subprocess.run([sys.executable,"-m","pip","wheel","--no-index","--no-deps",
                        "--no-build-isolation","-w",str(dist),str(source)],
                        check=True,capture_output=True,timeout=120)
        wheels=list(dist.glob("*.whl"))
        if len(wheels)!=1:raise ValueError("expected exactly one wheel")
        wheel=wheels[0]
        with zipfile.ZipFile(wheel) as z:
            names=z.namelist()
            if len(names)!=len(set(names)) or z.testzip() is not None:
                raise ValueError("invalid generated wheel")
            if not review_record(z)["matched"]:
                raise ValueError("generated wheel RECORD disagrees with archive")
            actual={n for n in names if n.startswith("packreceipt/")}
            if actual!=expected or any(not (n in expected or n.startswith("packreceipt-") and ".dist-info/" in n) for n in names):
                raise ValueError("wheel members differ from declared package scope")
            for name in expected:
                if z.read(name)!=(source/name).read_bytes():
                    raise ValueError("wheel package member bytes differ from staging")
        target=out_dir/wheel.name
        payload=wheel.read_bytes()
        with target.open("xb") as f:f.write(payload)
    print(f"{target.name} {len(payload)} bytes sha256={hashlib.sha256(payload).hexdigest()}")
    return target


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out-dir",type=Path,required=True)
    a=p.parse_args()
    try:build(a.out_dir)
    except (OSError,ValueError,zipfile.BadZipFile,subprocess.SubprocessError) as exc:
        p.exit(2,f"Wheel build unavailable: {type(exc).__name__}\n")


if __name__=="__main__":main()
