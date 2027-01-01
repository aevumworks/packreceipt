"""Actual Setuptools FileList over invented ordinary files only."""
import json
import os
from pathlib import Path
from contextlib import contextmanager
import tempfile
import time
import statistics
from recursive_manifest_roster import review

@contextmanager
def working(path):
    before=Path.cwd();os.chdir(path)
    try:yield
    finally:os.chdir(before)

def files(depth,branches,per):
    names=[]
    for d in range(depth+1):
        for b in range(branches):
            for i in range(per):
                p=Path("pkg") / f"branch{b}" / Path(*(["sub"]*d)) / (f"file{i}.txt" if i%2 else f"file{i}.bin")
                p.parent.mkdir(parents=True,exist_ok=True);p.write_text("invented",encoding="utf-8")
                names.append(p.as_posix())
    return sorted(names)

def actual(pattern):
    from setuptools.command.egg_info import FileList
    filelist=FileList();filelist.process_template_line("recursive-include pkg "+pattern)
    entries=[Path(p).as_posix() for p in filelist.files]
    filelist.sort();filelist.remove_duplicates()
    final=[Path(p).as_posix() for p in filelist.files]
    assert set(entries)==set(final) and len(final)==len(set(final))
    return entries

def replay():
    out=[]
    for depth in (0,1,3,6,9):
        with tempfile.TemporaryDirectory() as d,working(d):
            all_names=files(depth,2,6)
            for suffix in ("*","*.txt","*.bin"):
                original="**" if suffix=="*" else "**/"+suffix
                names=[n for n in all_names if suffix=="*" or n.endswith(suffix[1:])]
                baseline=actual(original);candidate=actual(suffix)
                r=review(names,baseline,candidate)
                assert r["matched"] and r["candidate"]["repeated_occurrences"]==0
                out.append({"depth":depth,"original":original,"candidate":suffix,**r})
    return out

def benchmark():
    with tempfile.TemporaryDirectory() as d,working(d):
        names=files(8,20,20);timing={"baseline":[],"candidate":[]};r=None
        for i in range(7):
            entries={}
            for label,pattern in (("baseline","**"),("candidate","*")) if i%2==0 else (("candidate","*"),("baseline","**")):
                start=time.perf_counter();entries[label]=actual(pattern);timing[label].append((time.perf_counter()-start)*1000)
            r=review(names,entries["baseline"],entries["candidate"]);assert r["matched"]
        return {"receipt":r,"median_ms":{k:statistics.median(v) for k,v in timing.items()}}
if __name__=="__main__":
    import sys
    print(json.dumps(benchmark() if "--benchmark" in sys.argv else replay(),sort_keys=True,indent=2))
