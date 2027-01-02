"""Native Git exports and explicit plan controls; all inputs fictional."""
import hashlib,json,os,subprocess,tempfile
from pathlib import Path
from examples.git_export_plan_review import compile_plan
from examples.zip_manifest_review import compare
from packreceipt.core import ReceiptError

def run():
    rows=[]
    with tempfile.TemporaryDirectory() as td:
        p=Path(td);repo=p/"fixture";repo.mkdir()
        env=dict(os.environ,GIT_AUTHOR_DATE="2026-01-01T00:00:00Z",GIT_COMMITTER_DATE="2026-01-01T00:00:00Z")
        def git(*a):return subprocess.check_output(["git","-C",str(repo),*a],env=env,timeout=15)
        git("init","-q");git("config","user.name","Fixture");git("config","user.email","fixture@example.invalid")
        files={".gitattributes":b"version.txt export-subst\nnotes.txt export-ignore\n","version.txt":b"version=$Format:%H$\n","notes.txt":b"sample text\n","readme.txt":b"ordinary\n","space file.txt":b"literal $Format:%h$\n"}
        for path,data in files.items():(repo/path).write_bytes(data)
        git("add",".");git("commit","-qm","fixture");commit=git("rev-parse","HEAD").decode().strip()
        plan=dict(commit=commit,actions={k:"copy" for k in files});plan["actions"].update({"notes.txt":"omit","version.txt":"subst-full-commit"})
        man,exe=compile_plan(repo,plan)
        expected={k:v for k,v in files.items() if k!="notes.txt"};expected["version.txt"]=b"version="+commit.encode()+b"\n"
        assert {r["path"]:r["sha256"] for r in man["files"]}=={k:hashlib.sha256(v).hexdigest() for k,v in expected.items()}
        for name,ref,flags,prefix,wanted in [("commit",commit,[],None,True),("prefix",commit,["--prefix=fixture/"],"fixture",True),
              ("tree",git("rev-parse","HEAD^{tree}").decode().strip(),[],None,False),("dirty-default",commit,[],None,True),
              ("dirty-opt-in",commit,["--worktree-attributes"],None,False)]:
            if name=="dirty-default":(repo/".gitattributes").write_bytes(b"notes.txt -export-ignore\nversion.txt export-ignore\n")
            archive=p/(name+".zip");archive.write_bytes(git("archive","--format=zip",*flags,ref))
            actual=p/(name+"-plan.json");actual.write_bytes(json.dumps(plan).encode());pin=hashlib.sha256(actual.read_bytes()).hexdigest()
            out=subprocess.run([os.sys.executable,"-S","-B","-m","examples.git_export_plan_review",str(repo),str(actual),str(archive),"--sha256",pin]+(["--strip-prefix",prefix] if prefix else []),capture_output=True)
            assert out.returncode==int(not wanted),(name,out.stdout,out.stderr)
            r=json.loads(out.stdout);assert r["matched"]==wanted
            rows.append(dict(case=name,exit=out.returncode,matched=r["matched"],issues=len(r["issues"])))
        wrong=subprocess.run([os.sys.executable,"-S","-B","-m","examples.git_export_plan_review",str(repo),str(actual),str(archive),"--sha256","0"*64],capture_output=True)
        assert wrong.returncode==2
        rows.append(dict(case="wrong-pin",exit=wrong.returncode))
        for name,actions in [("missing",dict((k,v) for k,v in plan["actions"].items() if k!="notes.txt")),
                ("unsupported",dict(plan["actions"],**{"space file.txt":"subst-full-commit"})),
                ("unexpected",dict(plan["actions"],extra="copy"))]:
            try:compile_plan(repo,dict(commit=commit,actions=actions))
            except ReceiptError:rows.append(dict(case=name,refused=True))
            else:raise AssertionError(name)
    return dict(cases=rows)
if __name__=="__main__":print(json.dumps(run(),sort_keys=True,separators=(",",":")))
