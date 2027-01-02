"""Real Git attribute drift controls and deterministic explicit ZIP delivery."""
import hashlib,json,os,subprocess,sys,tempfile
from pathlib import Path
from zipfile import ZipFile
from examples.git_export_plan_review import compile_plan
from examples.zip_manifest_review import compare

def run():
    with tempfile.TemporaryDirectory() as td:
        p=Path(td);repo=p/"fixture";repo.mkdir()
        env=dict(os.environ,GIT_AUTHOR_DATE="2026-01-01T00:00:00Z",GIT_COMMITTER_DATE="2026-01-01T00:00:00Z")
        def git(*a):return subprocess.check_output(["git","-C",str(repo),*a],env=env,timeout=15)
        git("init","-q");git("config","user.name","Fixture");git("config","user.email","fixture@example.invalid")
        files={".gitattributes":b"version.txt export-subst\nnotes.txt export-ignore\n","version.txt":b"version=$Format:%H$\n","notes.txt":b"sample\n","run.sh":b"#!/bin/sh\necho fixture\n","space file.txt":b"literal $Format:%h$\n"}
        for path,data in files.items():(repo/path).write_bytes(data)
        git("add",".");git("update-index","--chmod=+x","run.sh");git("commit","-qm","fixture");commit=git("rev-parse","HEAD").decode().strip()
        plan=dict(commit=commit,actions={k:"copy" for k in files});plan["actions"].update({"notes.txt":"omit","version.txt":"subst-full-commit"})
        approved=p/"plan.json";approved.write_text(json.dumps(plan));pin=hashlib.sha256(approved.read_bytes()).hexdigest()
        manifest,exe=compile_plan(repo,plan);assert exe=={"run.sh"}
        observations=[]
        def native(name,expected):
            out=p/(name+".zip");out.write_bytes(git("archive","--format=zip",commit))
            r=compare(manifest,out,required_executables=exe);assert r["matched"]==expected
            with ZipFile(out) as z:assert z.comment.decode()==commit
            observations.append(dict(case=name,git_matched=r["matched"],issues=len(r["issues"])))
        def staged(name,*,prefix=None,pin_arg=pin,wanted=0,existing=False):
            out=p/(name+".zip")
            if existing:out.write_bytes(b"previous")
            args=[sys.executable,"-S","-B","-m","examples.git_export_stage",str(repo),str(approved),str(out),"--sha256",pin_arg]
            if prefix:args+=["--prefix",prefix]
            r=subprocess.run(args,capture_output=True);assert r.returncode==wanted,(name,r.stdout,r.stderr)
            if wanted==0:
                report=json.loads(r.stdout);assert report["matched"] and compare(manifest,out,strip_prefix=prefix,required_executables=exe)["matched"]
                assert report["zip_sha256"]==hashlib.sha256(out.read_bytes()).hexdigest()
            elif existing:assert out.read_bytes()==b"previous"
            else:assert not out.exists()
            observations.append(dict(case=name,exit=r.returncode,created=wanted==0))
            return out
        native("clean-native",True)
        one=staged("clean-explicit")
        info=repo/".git/info/attributes";info.write_bytes(b"notes.txt -export-ignore\nversion.txt export-ignore\n")
        native("info-attribute-native",False)
        two=staged("info-attribute-explicit");assert one.read_bytes()==two.read_bytes()
        staged("prefix-explicit",prefix="fixture")
        staged("existing",wanted=2,existing=True);staged("stale-pin",pin_arg="0"*64,wanted=2)
        assert git("rev-parse","HEAD").decode().strip()==commit
        assert info.read_bytes()==b"notes.txt -export-ignore\nversion.txt export-ignore\n"
    return dict(observations=observations,repeated_zip_bytes_equal=True)
if __name__=="__main__":print(json.dumps(run(),sort_keys=True,separators=(",",":")))
