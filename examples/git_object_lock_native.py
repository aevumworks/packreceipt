"""Only invented local repositories; no network, builds or package execution."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from git_object_lock_review import review


def run(cmd,cwd,env):
    return subprocess.run(cmd,cwd=cwd,env=env,capture_output=True,text=True,timeout=25)


def git(root,env,*args):
    p=run(["git",*args],root,env)
    if p.returncode:raise RuntimeError(p.stderr)
    return p.stdout.strip()


def study(uv):
    with tempfile.TemporaryDirectory(prefix="git-object-receipt-") as td:
        root=Path(td)
        env=dict(os.environ,GIT_AUTHOR_DATE="2026-01-01T00:00:00Z",GIT_COMMITTER_DATE="2026-01-01T00:00:00Z",
                 UV_NO_PROGRESS="1")
        out=[]
        for fmt in ("sha1","sha256"):
            source=root/fmt;source.mkdir()
            git(source,env,"init","-q","--object-format="+fmt)
            (source/"pyproject.toml").write_text('[project]\nname="local-format-probe"\nversion="1.0"\nrequires-python=">=3.10"\ndependencies=[]\n')
            git(source,env,"add","pyproject.toml")
            git(source,env,"-c","user.name=Fixture","-c","user.email=fixture@example.invalid","commit","-qm","fixture")
            revision=git(source,env,"rev-parse","HEAD")
            observed_format=git(source,env,"rev-parse","--show-object-format")
            clone=root/(fmt+"-clone")
            git(root,env,"clone","-q","--no-checkout",source.as_uri(),str(clone))
            clone_matches=git(clone,env,"rev-parse","HEAD")==revision and git(clone,env,"rev-parse","--show-object-format")==fmt
            for mode in ("head","revision"):
                project=root/(fmt+"-"+mode);project.mkdir()
                uri=source.as_uri()
                dep=uri if mode=="head" else uri+"@"+revision
                (project/"pyproject.toml").write_text('[project]\nname="format-client"\nversion="1.0"\nrequires-python=">=3.10"\ndependencies=["local-format-probe @ git+'+dep+'"]\n')
                p=run([uv,"lock","--no-index","--no-build","--offline","--no-python-downloads"],project,dict(env,UV_CACHE_DIR=str(project/"cache")))
                lock=project/"uv.lock"
                if lock.exists():
                    locator=uri if mode=="head" else uri+"?rev="+revision
                    ok=review({"local-format-probe":{"locator":locator,"object_format":observed_format,"revision":revision}},lock.read_bytes())["matched"]
                else:ok=False
                out.append({"format":fmt,"mode":mode,"revision_length":len(revision),"native_git_clone_matches":clone_matches,"uv_exit":p.returncode,
                            "lock_exists":lock.exists(),"lock_matches":ok,"algorithm_mismatch":"mismatched algorithms" in p.stderr})
        return {"uv":run([uv,"--version"],root,env).stdout.split()[1],"cases":out}


if __name__=="__main__":
    print(json.dumps(study(sys.argv[1]),sort_keys=True,indent=2))
