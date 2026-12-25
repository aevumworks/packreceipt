"""Bounded actual-file scale replay for PackReceipt; all data is fictional."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parents[1]


def digest(data):
    return hashlib.sha256(data).hexdigest()


def snapshot_report(rows,side):
    return {r[side]["path"]:(r[side]["size"],r[side]["sha256"])
            for r in rows if r[side] is not None}


def replay(out):
    out=out.resolve()
    out.mkdir(exist_ok=False)
    folder=out/"delivery"
    folder.mkdir()
    expected={}
    for i in range(20_000):
        d=folder/f"group-{i//100:03d}"
        d.mkdir(exist_ok=True)
        path=d/f"item-{i:05d}.txt"
        data=(f"{i:08d}"+":"+"a"*2039).encode("ascii")
        path.write_bytes(data)
        expected[path.relative_to(folder).as_posix()]=(len(data),digest(data))
    def command(args,code):
        start=time.perf_counter()
        proc=subprocess.run([sys.executable,"-B","-m","packreceipt",*map(str,args)],
                            cwd=ROOT,capture_output=True,text=True)
        if proc.returncode!=code:
            raise ValueError(f"unexpected CLI exit {proc.returncode}: {proc.stderr}")
        return round(time.perf_counter()-start,3)
    scan=command(["scan",folder,"--out",out/"before.json"],0)
    manifest=json.loads((out/"before.json").read_text(encoding="utf-8"))
    initial={r["path"]:(r["size"],r["sha256"]) for r in manifest["files"]}
    if initial!=expected:
        raise ValueError("initial receipt differs from generated file oracle")
    path=folder/"group-000/item-00000.txt"
    path.write_bytes(path.read_bytes()[:-1]+b"b")
    (folder/"group-000/item-00001.txt").rename(folder/"group-000/renamed-00001.txt")
    (folder/"group-000/item-00002.txt").unlink()
    (folder/"group-000/new.txt").write_bytes(b"new content")
    times={}
    for name,options in (("compact",["--changes-only"]),("full",[])):
        times[name]=command(["verify",out/"before.json",folder,"--html",out/(name+".html"),
                            "--json",out/(name+".json"),*options],1)
    compact,full=(json.loads((out/(n+".json")).read_text(encoding="utf-8"))
                 for n in ("compact","full"))
    current={}
    for f in sorted(folder.rglob("*.txt")):
        data=f.read_bytes()
        current[f.relative_to(folder).as_posix()]=(len(data),digest(data))
    expected_counts={"modified":1,"moved":1,"added":1,"removed":1,"unchanged":19997}
    if (compact["counts"]!=expected_counts or len(compact["files"])!=20001
            or compact["files"]!=full["files"]
            or snapshot_report(compact["files"],"before")!=expected
            or snapshot_report(compact["files"],"after")!=current):
        raise ValueError("file receipt differs from independent byte oracle")
    return {"files_before":len(expected),"files_after":len(current),
            "bytes_before":sum(s for s,_ in expected.values()),
            "bytes_after":sum(s for s,_ in current.values()),
            "counts":compact["counts"],
            "all_before_and_after_digests_agree":True,
            "html_bytes":{n:(out/(n+".html")).stat().st_size for n in ("compact","full")},
            "html_rows":{n:(out/(n+".html")).read_text(encoding="utf-8").count('class="file-row ')
                         for n in ("compact","full")},
            "observed_wall_seconds":{"scan":scan,**times},
            "scope":"actual fictional files; one local filesystem, no cold-cache or browser benchmark"}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",required=True,type=Path)
    a=p.parse_args()
    print(json.dumps(replay(a.out),indent=2))
