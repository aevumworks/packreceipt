"""Pinned real wheels, a temporary relabeling control, and pip dry-run only."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile
from examples.wheel_tag_replay import write_variant
from packreceipt.wheel_review import inspect

PINS={"x86_64":"d6dd0be5b5b189d31db7cda48b91d7e0a9795f31430b7f271219ab30f1d3ac9d",
      "aarch64":"3a7e8ae81ae39e62a41ec302f972ba6ae23a5c5396c8e60113e9066ef893da0d"}
def replay(x86,arm):
    for path,arch in ((x86,"x86_64"),(arm,"aarch64")):
        assert hashlib.sha256(path.read_bytes()).hexdigest()==PINS[arch]
        r=inspect(path,require_elf64_machine=arch)
        assert r["matched"]
    with TemporaryDirectory() as d:
        dest=Path(d)/x86.name
        with ZipFile(arm) as z:
            original={n:z.read(n) for n in z.namelist() if not n.endswith("/")}
        parts={n.replace("aarch64","x86_64"):b.replace(b"aarch64",b"x86_64") if n.endswith(".dist-info/WHEEL") else b for n,b in original.items()}
        record,=[n for n in parts if n.endswith(".dist-info/RECORD")]
        write_variant(dest,parts,record)
        actual,=[n for n in original if n.endswith(".so")]
        with ZipFile(dest) as z:
            assert z.read(actual.replace("aarch64","x86_64"))==original[actual]
        assert inspect(dest)["matched"]
        result=inspect(dest,require_elf64_machine="x86_64")
        assert not result["matched"] and result["checks"]["elf64_machine"]["elf_members"][0]["machine"]==183
        rows=[]
        for label,path in (("genuine_x86",x86),("relabelled_arm",dest),("genuine_arm",arm)):
            cmd=[sys.executable,"-m","pip","--isolated","install","--dry-run","--ignore-installed","--no-index","--no-deps","--only-binary=:all:","--platform","manylinux_2_17_x86_64","--python-version","3.12","--implementation","cp","--abi","cp312",str(path)]
            p=subprocess.run(cmd,capture_output=True,timeout=30)
            rows.append({"variant":label,"pip_dry_run_exit":p.returncode,"self_receipt":inspect(path)["matched"],"x86_machine_review":inspect(path,require_elf64_machine="x86_64")["matched"]})
        assert [r["pip_dry_run_exit"] for r in rows]==[0,0,1]
        assert [r["x86_machine_review"] for r in rows]==[True,False,False]
        return rows
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("x86",type=Path);p.add_argument("arm",type=Path);a=p.parse_args()
    print(json.dumps(replay(a.x86,a.arm),sort_keys=True))
