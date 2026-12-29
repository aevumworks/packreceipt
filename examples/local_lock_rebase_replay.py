"""Actual offline pip lock at common root; scoped rebase, verified install."""
import json,os,sys,subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from examples.local_lock_source_replay import BACKEND
from packreceipt.local_lock_review import sha,capture,review
from packreceipt.local_lock_rebase import rebase
import pip

def replay():
    with TemporaryDirectory(prefix="lock-rebase-") as tmp:
        root=Path(tmp);pkg=root/"pkg";pkg.mkdir();app=root/"app";locks=app/"locks";locks.mkdir(parents=True)
        (pkg/"pyproject.toml").write_text('[build-system]\nrequires=[]\nbuild-backend="backend"\nbackend-path=["."]\n[project]\nname="localdemo"\nversion="1.0.0"\n',encoding="utf8")
        (pkg/"backend.py").write_text(BACKEND,encoding="utf8")
        payload=b'VALUE = "approved"\n';(pkg/"payload.py").write_bytes(payload)
        env={**os.environ,"PIP_NO_INDEX":"1","PIP_CONFIG_FILE":os.devnull,"PIP_DISABLE_PIP_VERSION_CHECK":"1","PYTHONDONTWRITEBYTECODE":"1","PIP_NO_CACHE_DIR":"1"}
        def run(*args,cwd=root):
            return subprocess.run([sys.executable,"-B","-m","pip",*args],cwd=cwd,env=env,capture_output=True,timeout=40)
        direct=run("lock","--no-index","--no-build-isolation","../pkg","-o","pylock.toml",cwd=app)
        common=run("lock","--no-index","--no-build-isolation","./pkg","-o","pylock.toml")
        if common.returncode:raise ValueError(common.stderr.decode(errors="replace"))
        original=root/"pylock.toml";pin=sha(original.read_bytes());target=locks/"pylock.toml"
        result=rebase(root,original,target,pin)
        contract=app/"approved-sources.json";compiled=capture(root,target,contract,result["candidate_sha256"])
        checked=review(root,target,contract,compiled["contract_sha256"])
        installed=run("install","--no-index","--no-build-isolation","--target",str(root/"site"),"-r","locks/pylock.toml",cwd=app)
        if installed.returncode:raise ValueError(installed.stderr.decode(errors="replace"))
        if (root/"site/localdemo/__init__.py").read_bytes()!=payload:raise ValueError("installed payload")
        if sha(original.read_bytes())!=pin or not checked["matched"]:raise ValueError("source lock/roster")
        return {"pip":pip.__version__,"direct_sibling_exit":direct.returncode,"common_root_exit":common.returncode,
                "rebased_locations_match":result["matched_locations"],"approved_source_matches":checked["matched"],
                "install_exit":installed.returncode,"installed_payload_matches":True,"original_lock_unchanged":True}
if __name__=="__main__":print(json.dumps(replay(),sort_keys=True,indent=2))
