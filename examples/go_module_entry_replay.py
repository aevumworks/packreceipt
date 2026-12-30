"""Native package-discovery replay for a trusted Go SDK source checkout.

No example is built or run. Module downloads are disabled, caches are
temporary, and -find is a package lookup rather than a compilation.
"""
import argparse,json,os,re,subprocess,tempfile
from pathlib import Path

REVISION="3300ba5d054f6dab3fd856746756fb85c34a3e77"
MODULE="github.com/openai/openai-go/examples"
EXAMPLES=("audio-transcriptions","azure","azure-identity","bedrock","bedrock-runtime",
          "beta-agents","deferred-tools","image-generation","image-streaming",
          "mutual-tls","responses","responses-streaming","responses-websocket",
          "retries","structured-outputs","vectorstorefilebatch")

def replay(root,go):
    root=Path(root).resolve()
    if (root/"go.work").exists() or (root/"examples"/"go.work").exists():
        raise ValueError("expected separate module checkout without go.work")
    for file,module in ((root/"go.mod","github.com/openai/openai-go/v4"),
                        (root/"examples"/"go.mod",MODULE)):
        if re.search(r"(?m)^module\s+(\S+)\s*$",file.read_text(encoding="utf-8")).group(1)!=module:
            raise ValueError("source module identity differs")
    actual=tuple(sorted(p.name for p in (root/"examples").iterdir() if p.is_dir()
                        and any(re.search(r"(?m)^package\s+main\s*$",g.read_text(encoding="utf-8")) for g in p.glob("*.go") if not g.name.endswith("_test.go"))))
    if actual!=EXAMPLES:raise ValueError("expected source example roster")
    with tempfile.TemporaryDirectory(prefix="go-entry-") as td:
        env={**os.environ,"GOWORK":"off","GOPROXY":"off","GOSUMDB":"off","GOTOOLCHAIN":"local",
             "GOENV":"off","GOFLAGS":"","GOCACHE":str(Path(td)/"cache"),"GOMODCACHE":str(Path(td)/"modules")}
        def run(args):
            return subprocess.run([go,*args],cwd=root,env=env,capture_output=True,text=True,timeout=30)
        version=run(["version"])
        if version.returncode!=0:raise ValueError("Go runtime unavailable")
        rows=[]
        for name in EXAMPLES:
            path="examples/"+name
            a=run(["list","-find","-buildvcs=false","./"+path])
            b=run(["-C",path,"list","-find","-buildvcs=false","-json","."])
            j=json.loads(b.stdout) if b.returncode==0 else {}
            row={"path":path,"root_exit":a.returncode,"nested_exit":b.returncode,
                 "root_module_path_error":"main module" in a.stderr and "does not contain package" in a.stderr,
                 "nested_package":j.get("ImportPath"),"module":j.get("Module",{}).get("Path"),"name":j.get("Name")}
            if not (row["root_exit"]==1 and row["root_module_path_error"] and row["nested_exit"]==0
                    and row["module"]==MODULE and row["name"]=="main" and row["nested_package"]==MODULE+"/"+name):
                raise ValueError("package discovery did not match expected pinned source: "+path)
            rows.append(row)
    return {"go":version.stdout.strip(),"source":REVISION,"cases":rows}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source");p.add_argument("--go",default="go");a=p.parse_args()
    print(json.dumps(replay(a.source,a.go),indent=2,sort_keys=True))
