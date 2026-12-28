"""Build an inspected wheel from only the declared release source files."""
import argparse
import configparser
import hashlib
import os
from datetime import datetime, timezone
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import zipfile

from build_release import ROOT, release_files, review_wheel_identity
from wheel_entrypoint_review import decode_contract, review_archive as review_entrypoints
from wheel_tag_review import review_archive as review_tags
from packreceipt.wheel_dependency_review import decode_contract as decode_dependencies, metadata_from_archive


def wheel_timestamp(epoch):
    # ZIP timestamps cover 1980 through 2107 at two-second resolution.
    if type(epoch) is not int or not 315532800 <= epoch <= 4354819199:
        raise ValueError("source date epoch outside ZIP timestamp range")
    stamp = datetime.fromtimestamp(epoch, timezone.utc)
    return (stamp.year, stamp.month, stamp.day, stamp.hour, stamp.minute, stamp.second // 2 * 2)


def build(out_dir, source_date_epoch=None):
    expected_timestamp = None
    env = os.environ.copy()
    if source_date_epoch is not None:
        expected_timestamp = wheel_timestamp(source_date_epoch)
        env["SOURCE_DATE_EPOCH"] = str(source_date_epoch)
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
                        check=True,capture_output=True,timeout=120,env=env)
        wheels=list(dist.glob("*.whl"))
        if len(wheels)!=1:raise ValueError("expected exactly one wheel")
        wheel=wheels[0]
        with zipfile.ZipFile(wheel) as z:
            names=z.namelist()
            if len(names)!=len(set(names)) or z.testzip() is not None:
                raise ValueError("invalid generated wheel")
            if expected_timestamp is not None and any(
                    info.date_time != expected_timestamp for info in z.infolist()):
                raise ValueError("wheel did not honor requested source date epoch")
            contract=source/"scripts/release_console_contract.json"
            with contract.open("rb") as stream:approved=decode_contract(stream.read(128*1024+1))
            entrypoints=review_entrypoints(z,approved)
            if not entrypoints["record_matches"]:
                raise ValueError("generated wheel RECORD disagrees with archive")
            if not entrypoints["matched"]:
                raise ValueError("generated console scripts disagree with release contract")
            if not review_tags(z,wheel.name,require_universal=True)["matched"]:
                raise ValueError("generated wheel compatibility declarations disagree with universal pure-wheel policy")
            with (source/"scripts/release_dependency_contract.json").open("rb") as stream:
                dependencies, _ = decode_dependencies(stream.read(128*1024+1))
            if metadata_from_archive(z) != dependencies:
                raise ValueError("generated wheel dependency declarations disagree with release contract")
            if not review_wheel_identity(z,wheel.name)["matched"]:
                raise ValueError("generated wheel identity disagrees with approved source")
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
    p.add_argument("--source-date-epoch", type=int,
                   help="explicit UTC ZIP timestamp (Unix seconds), verified in the wheel")
    a=p.parse_args()
    try:build(a.out_dir, a.source_date_epoch)
    except (OSError,ValueError,zipfile.BadZipFile,subprocess.SubprocessError,configparser.Error) as exc:
        p.exit(2,f"Wheel build unavailable: {type(exc).__name__}\n")


if __name__=="__main__":main()
