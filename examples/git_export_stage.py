"""Build a new deterministic ordinary-file ZIP from an explicitly approved Git export plan."""
import argparse,hashlib,json,os,subprocess,tempfile
from pathlib import Path
from zipfile import ZIP_STORED,ZipFile,ZipInfo
from packreceipt.core import ReceiptError,validate_path
from examples.git_export_plan_review import compile_plan,load
from examples.zip_manifest_review import compare

def build(repo,plan,destination,prefix=None):
    dest=Path(destination)
    if os.path.lexists(dest):raise ReceiptError("destination already exists")
    if prefix is not None:
        validate_path(prefix)
        if "/" in prefix:raise ReceiptError("single root prefix only")
    manifest,executables=compile_plan(repo,plan)
    commit=plan["commit"]
    with tempfile.TemporaryDirectory(prefix=".git-export-",dir=dest.parent) as td:
        staged=Path(td)/"candidate.zip"
        expected_modes={}
        with ZipFile(staged,"w",compression=ZIP_STORED) as z:
            z.comment=commit.encode("ascii")
            for r in sorted(manifest["files"],key=lambda r:r["path"]):
                path=r["path"]
                # Read ordinary blob content, never consult worktree attributes.
                raw=subprocess.check_output(["git","-C",str(repo),"cat-file","blob",f"{commit}:{path}"],timeout=30)
                if plan["actions"][path]=="subst-full-commit":
                    raw=raw.replace(b"$Format:%H$",commit.encode("ascii"))
                if len(raw)!=r["size"] or hashlib.sha256(raw).hexdigest()!=r["sha256"]:
                    raise ReceiptError("staged content differs from independently compiled manifest")
                name=f"{prefix}/{path}" if prefix else path
                info=ZipInfo(name,date_time=(2020,1,1,0,0,0))
                info.create_system=3;mode=0o100755 if path in executables else 0o100644
                info.external_attr=mode<<16;expected_modes[name]=mode
                z.writestr(info,raw)
        review=compare(manifest,staged,strip_prefix=prefix,required_executables=executables)
        if not review["matched"]:raise ReceiptError("staged archive rejected")
        with ZipFile(staged) as z:
            if {i.filename:i.external_attr>>16 for i in z.infolist()}!=expected_modes:
                raise ReceiptError("staged file mode mismatch")
        digest=hashlib.sha256()
        with staged.open("rb") as f:
            for b in iter(lambda:f.read(65536),b""):digest.update(b)
        os.link(staged,dest)
    return dict(matched=True,commit=commit,files=len(expected_modes),zip_sha256=digest.hexdigest())

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("repository",type=Path);p.add_argument("plan",type=Path);p.add_argument("destination",type=Path);p.add_argument("--sha256",required=True);p.add_argument("--prefix");a=p.parse_args()
    try:r=build(a.repository,load(a.plan,a.sha256),a.destination,a.prefix)
    except (OSError,ValueError,TypeError,KeyError,RuntimeError,subprocess.SubprocessError):
        print(json.dumps({"matched":False,"error":"invalid or rejected export"}));return 2
    print(json.dumps(r));return 0
if __name__=="__main__":raise SystemExit(main())
