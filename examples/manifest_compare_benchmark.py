"""Synthetic in-memory manifest comparison benchmark; no files or network read.

Run against two trusted source checkouts with PYTHONPATH set to each checkout:
  python /path/to/manifest_compare_benchmark.py --size 50000
Compare report digests (must match) separately from local CPU / peak memory.
Input creation, validation, and report digest calculation are outside timing.
"""
import argparse
import gc
import hashlib
import json
import random
import statistics
import time
import tracemalloc
from packreceipt.core import SCHEMA, compare, validate_manifest


def fixture(n, kind, shuffled):
    old, new = [], []
    for i in range(n):
        path = f"目录 {i%127:03d}/entry-{i:08d}.txt"
        data = str(i if kind != "ambiguous" else i%29).encode()
        item = {"path":path,"size":len(data),"sha256":hashlib.sha256(data).hexdigest()}
        old.append(item)
        if kind == "same" or i%5 == 0:
            new.append(dict(item))
        elif i%5 == 1:
            new.append(dict(item,sha256=hashlib.sha256(b"edited").hexdigest(),size=6))
        elif i%5 in (2,3):
            new.append(dict(item,path="new/"+path))
        else:
            data = f"extra-{i}".encode()
            new.append({"path":"extra/"+path,"size":len(data),"sha256":hashlib.sha256(data).hexdigest()})
    for seed, entries in ((4, old),(7, new)):
        entries.sort(key=lambda row:row["path"])
        if shuffled:random.Random(seed).shuffle(entries)
    return tuple(validate_manifest({"schema":SCHEMA,"algorithm":"sha256","label":label,"files":entries})
                 for label, entries in (("before",old),("after",new)))


def run(n, repeats):
    results=[]
    for kind in ("same","mixed","ambiguous"):
        for shuffled in (False,True):
            a,b=fixture(n,kind,shuffled)
            timings=[]
            for _ in range(repeats):
                gc.collect();start=time.process_time();report=compare(a,b)
                timings.append(time.process_time()-start);del report
            gc.collect();tracemalloc.start()
            report=compare(a,b);_,peak=tracemalloc.get_traced_memory();tracemalloc.stop()
            report.pop("created_at")
            digest=hashlib.sha256(json.dumps(report,sort_keys=True,separators=(",",":")).encode()).hexdigest()
            results.append({"kind":kind,"shuffled":shuffled,"input_entries":n,"counts":report["counts"],
                            "report_sha256":digest,"cpu_seconds_median":round(statistics.median(timings),6),
                            "extra_peak_bytes":peak})
    return results


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--size",type=int,default=20000)
    p.add_argument("--repeats",type=int,default=3);args=p.parse_args()
    if not 1<=args.size<=100000 or not 1<=args.repeats<=10:p.error("bounded size and repeats required")
    print(json.dumps(run(args.size,args.repeats),sort_keys=True,indent=2))
