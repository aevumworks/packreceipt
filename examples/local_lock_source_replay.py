"""A native pip path lock with two different independently observed installations."""
import hashlib
import json
import os
import shutil
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from packreceipt.local_lock_review import capture, review

BACKEND='''from pathlib import Path
import hashlib,base64,csv,io,zipfile
def build_wheel(wheel_directory, config_settings=None, metadata_directory=None):
    name="localdemo-1.0.0-py3-none-any.whl"
    prefix="localdemo-1.0.0.dist-info/"
    entries={"localdemo/__init__.py":Path(__file__).with_name("payload.py").read_bytes(),
      prefix+"METADATA":b"Metadata-Version: 2.1\\nName: localdemo\\nVersion: 1.0.0\\n",
      prefix+"WHEEL":b"Wheel-Version: 1.0\\nRoot-Is-Purelib: true\\nTag: py3-none-any\\n"}
    record=io.StringIO()
    writer=csv.writer(record,lineterminator="\\n")
    for path,data in entries.items():
        digest=base64.urlsafe_b64encode(hashlib.sha256(data).digest()).decode().rstrip("=")
        writer.writerow([path,"sha256="+digest,len(data)])
    writer.writerow([prefix+"RECORD","",""])
    entries[prefix+"RECORD"]=record.getvalue().encode()
    with zipfile.ZipFile(Path(wheel_directory)/name,"w") as z:
        for path,data in entries.items():z.writestr(path,data)
    return name
'''


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def replay():
    with TemporaryDirectory(prefix="local-lock-source-") as tmp:
        root=Path(tmp)
        folder=root/"pkg";folder.mkdir()
        (folder/"pyproject.toml").write_text(
            '[build-system]\nrequires=[]\nbuild-backend="backend"\nbackend-path=["."]\n'
            '[project]\nname="localdemo"\nversion="1.0.0"\n',encoding="utf8")
        (folder/"backend.py").write_text(BACKEND,encoding="utf8")
        original=b'VALUE = "approved"\n'
        altered=b'VALUE = "changed"\n'
        payload=folder/"payload.py";payload.write_bytes(original)
        env={**os.environ,"PYTHONDONTWRITEBYTECODE":"1","PIP_DISABLE_PIP_VERSION_CHECK":"1",
             "PIP_NO_INDEX":"1","PIP_NO_CACHE_DIR":"1","PIP_CONFIG_FILE":os.devnull}
        def pip(*args,cwd=root):
            r=subprocess.run([sys.executable,"-B","-m","pip",*args],cwd=cwd,env=env,
                             capture_output=True,timeout=45)
            if r.returncode!=0:raise RuntimeError(r.stderr.decode(errors="replace"))
        pip("lock","--no-index","--no-build-isolation","./pkg","-o","pylock.toml")
        lock=root/"pylock.toml";pin=sha(lock);contract=root/"approved.json"
        compiled=capture(root,lock,contract,pin)
        baseline=review(root,lock,contract,compiled["contract_sha256"])
        pip("install","--no-index","--no-build-isolation","--target",str(root/"site-a"),"-r","pylock.toml")
        installed_a=(root/"site-a/localdemo/__init__.py").read_bytes()
        assert installed_a==original
        untouched=review(root,lock,contract,compiled["contract_sha256"])
        assert untouched["matched"]
        payload.write_bytes(altered)
        changed=review(root,lock,contract,compiled["contract_sha256"])
        pip("install","--no-index","--no-build-isolation","--target",str(root/"site-b"),"-r","pylock.toml")
        installed_b=(root/"site-b/localdemo/__init__.py").read_bytes()
        assert installed_b==altered and installed_a!=installed_b and sha(lock)==pin
        assert baseline["matched"] and not changed["matched"]
        assert changed["packages"]["localdemo"]["changed"]==["payload.py"]
        moved=root/"relocated";moved.mkdir()
        shutil.copytree(folder,moved/"pkg")
        moved_payload=moved/"pkg/payload.py"
        moved_payload.write_bytes(original)
        moved_lock=moved/"pylock.toml";moved_lock.write_bytes(lock.read_bytes())
        relocated=review(moved,moved_lock,contract,compiled["contract_sha256"])
        assert relocated["matched"]
        pip("install","--no-index","--no-build-isolation","--target",str(root/"site-c"),
            "-r","pylock.toml",cwd=moved)
        assert (root/"site-c/localdemo/__init__.py").read_bytes()==original
        moved_payload.write_bytes(altered)
        relocated_changed=review(moved,moved_lock,contract,compiled["contract_sha256"])
        pip("install","--no-index","--no-build-isolation","--target",str(root/"site-d"),
            "-r","pylock.toml",cwd=moved)
        assert (root/"site-d/localdemo/__init__.py").read_bytes()==altered
        assert not relocated_changed["matched"] and sha(moved_lock)==pin
        return {"native_pip_installs":4,"lock_unchanged":True,"source_files_approved":3,
                "baseline_matches":baseline["matched"],"post_install_unchanged":untouched["matched"],
                "changed_source_matches":changed["matched"],"changed_paths":["payload.py"],
                "relocated_matches":relocated["matched"],
                "relocated_changed_matches":relocated_changed["matched"],
                "installed_file_different":True,"no_network":True}


if __name__=="__main__":print(json.dumps(replay(),sort_keys=True,indent=2))
