"""Compare the original PackReceipt release against a trusted development zipapp."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

OLD_SHA="105364d30dbccdd7630d28ac443abd8e2a3ee1f99a4ae3466207dda99ab922d8"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def replay(old,development):
    development=Path(development).resolve()
    apps=[("development",development)]
    if old is not None:
        old=Path(old).resolve()
        if sha(old)!=OLD_SHA:
            raise ValueError("original published v0.1.0 digest required")
        apps.insert(0,("released",old))
    results={}
    with TemporaryDirectory() as td:
        root=Path(td).resolve()
        for label,app in apps:
            case=root/label;case.mkdir()
            sender=case/"sender";sender.mkdir()
            (sender/"note.txt").write_bytes(b"v1")
            (sender/"guide.txt").write_bytes(b"guide")
            received=case/"received";shutil.copytree(sender,received)
            receipt=case/"receipt.json"
            observed={}

            def run(name,args,expected):
                p=subprocess.run([sys.executable,"-I",str(app),*map(str,args)],
                                 cwd=case,capture_output=True,text=True,timeout=20)
                if p.returncode!=expected:
                    raise AssertionError((label,name,p.returncode,p.stderr))
                observed[name]=p.returncode
                return p.stdout

            dev=label=="development"
            version=run("version",["--version"],0).strip()
            run("scan",["scan",sender,"--out",receipt],0)
            raw=receipt.read_bytes()
            run("complete",["verify",receipt,received,"--html",case/"complete.html"],0)
            (received/"note.txt").write_bytes(b"v2")
            run("same_size_changed",["verify",receipt,received,"--html",case/"changed.html"],1)
            changed=case/"compact.html"
            run("compact",["verify",receipt,received,"--html",changed,"--changes-only"],1 if dev else 2)
            if dev:
                if not changed.is_file() or changed.read_text(encoding="utf-8").count('class="file-row ')!=1:
                    raise AssertionError("unexpected compact report")
            elif changed.exists():raise AssertionError("unsupported flag produced report")
            (received/"note.txt").write_bytes(b"v1")
            pinned=case/"pin.html"
            run("approved_manifest_pin",["verify",receipt,received,"--html",pinned,
                                         "--require-manifest-sha256",sha(receipt)],0 if dev else 2)
            wrong=case/"wrong.html"
            run("wrong_manifest_pin",["verify",receipt,received,"--html",wrong,
                                      "--require-manifest-sha256","0"*64],2)
            if wrong.exists():raise AssertionError("wrong pin produced report")
            demo=run("demo",["demo"],0 if dev else 2)
            if dev and not json.loads(demo)["demo_ok"]:raise AssertionError("demo failed")
            # Manifest-only policy controls; do not create reserved names or
            # mutually case-colliding files on the host.
            policy=json.loads(raw)
            policy["files"][0]["path"]="NUL.txt"
            badname=case/"name.json";badname.write_text(json.dumps(policy))
            run("windows_names",["windows-names",badname],1 if dev else 2)
            policy["files"][0]["path"]="A.txt"
            policy["files"][1]["path"]="a.txt"
            collision=case/"case.json";collision.write_text(json.dumps(policy))
            run("portability",["portability",collision],1 if dev else 2)
            duplicate=case/"duplicate.json"
            duplicate.write_text(raw.decode().replace('"files":','"files": [], "files":',1),encoding="utf-8")
            dup_report=case/"duplicate.html"
            run("duplicate_manifest",["verify",duplicate,received,"--html",dup_report],2 if dev else 0)
            if dup_report.exists()==dev:raise AssertionError("duplicate report behavior")
            if receipt.read_bytes()!=raw or (sender/"note.txt").read_bytes()!=b"v1":
                raise AssertionError("input changed")
            results[label]={"version":version,"sha256":sha(app),"exit_codes":observed}
    return results


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("development",type=Path);p.add_argument("--original",type=Path)
    a=p.parse_args()
    print(json.dumps(replay(a.original,a.development),sort_keys=True,indent=2))


if __name__=="__main__":main()
