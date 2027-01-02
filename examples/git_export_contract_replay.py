"""Real Git archive attribute contract versus a raw tree manifest."""
import hashlib,json,os,subprocess,tempfile
from pathlib import Path
from zipfile import ZipFile
from examples.git_tree_zip_review import tree_inventory
from examples.zip_manifest_review import compare
from packreceipt.core import SCHEMA,validate_manifest

def run():
    with tempfile.TemporaryDirectory() as td:
        p=Path(td);repo=p/"fixture";repo.mkdir()
        env=dict(os.environ,GIT_AUTHOR_DATE="2026-01-01T00:00:00Z",GIT_COMMITTER_DATE="2026-01-01T00:00:00Z")
        def git(*args):return subprocess.check_output(["git","-C",str(repo),*args],env=env,timeout=15)
        git("init","-q");git("config","user.name","Fixture");git("config","user.email","fixture@example.invalid")
        files={".gitattributes":b"version.txt export-subst\nnotes.txt export-ignore\n","version.txt":b"version=$Format:%H$\n","notes.txt":b"sample text\n","readme.txt":b"ordinary\n"}
        for name,b in files.items():(repo/name).write_bytes(b)
        git("add",".");git("commit","-qm","fixture");commit=git("rev-parse","HEAD").decode().strip()
        raw,_=tree_inventory(repo,commit)
        # Independent explicit export contract, not inventory made from an archive.
        expected={k:v for k,v in files.items() if k!="notes.txt"}
        expected["version.txt"]=b"version="+commit.encode()+b"\n"
        manifest=validate_manifest({"schema":SCHEMA,"algorithm":"sha256","label":commit,"files":[{"path":k,"size":len(v),"sha256":hashlib.sha256(v).hexdigest()} for k,v in expected.items()]})
        cases=[]
        for name,ref,flags in [("commit",commit,[]),("tree",git("rev-parse","HEAD^{tree}").decode().strip(),[]),("dirty-default",commit,[]),("dirty-opt-in",commit,["--worktree-attributes"])]:
            if name=="dirty-default":(repo/".gitattributes").write_bytes(b"notes.txt -export-ignore\nversion.txt export-ignore\n")
            out=p/(name+".zip");out.write_bytes(git("archive","--format=zip",*flags,ref))
            with ZipFile(out) as z:comment_matches=z.comment.decode()==commit
            a=compare(raw,out);b=compare(manifest,out)
            cases.append(dict(case=name,raw_matches=a["matched"],export_matches=b["matched"],comment_matches=comment_matches,export_issues=b["issues"]))
        assert [r["export_matches"] for r in cases]==[True,False,True,False]
        assert [r["comment_matches"] for r in cases]==[True,False,True,True]
        assert all(not r["raw_matches"] for r in cases)
    return dict(cases=cases)
if __name__=="__main__":print(json.dumps(run(),sort_keys=True,separators=(",",":")))
