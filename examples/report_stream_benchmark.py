"""Compare a trusted baseline renderer with the current temporary-spool renderer."""
import importlib.util, pathlib, sys, tempfile, time, tracemalloc, hashlib
sys.path.insert(0,str(pathlib.Path.cwd()))
from packreceipt.report import iter_render, render
from packreceipt.core import compare, SCHEMA
spec=importlib.util.spec_from_file_location("packreceipt.oldreport",sys.argv[1]);old=importlib.util.module_from_spec(spec);spec.loader.exec_module(old)
n=int(sys.argv[2]) if len(sys.argv)>2 else 50000
entries=[dict(path=f"报告/section-{i//100:03d}/item-{i:06d}.txt",size=i,sha256=hashlib.sha256(str(i).encode()).hexdigest()) for i in range(n)]
m=dict(schema=SCHEMA,algorithm="sha256",label="fictional",files=entries)
other={**m,"files":[{**r,"sha256":"a"*64} if i%3==0 else r for i,r in enumerate(entries)]}
result=compare(m,other)
result["created_at"]="2027-01-01T00:00:00Z"
def measure(fn):
 tracemalloc.start();t=time.perf_counter();digest,size=fn();ms=1000*(time.perf_counter()-t);peak=tracemalloc.get_traced_memory()[1];tracemalloc.stop();return digest,size,peak,ms
def baseline():
 raw=old.render(result,"zh").encode("utf-8")
 return hashlib.sha256(raw).hexdigest(),len(raw)
def candidate():
 with tempfile.TemporaryFile(mode="w+b") as f:
  for c in iter_render(result,"zh"):f.write(c.encode("utf-8"))
  size=f.tell();f.seek(0);h=hashlib.sha256()
  for chunk in iter(lambda:f.read(65536),b""):h.update(chunk)
  digest=h.hexdigest()
 return digest,size
a=measure(baseline);b=measure(candidate);assert a[:2]==b[:2],(a,b);print(n,a,b, "reduction",1-b[2]/a[2])
