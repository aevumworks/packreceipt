"""Actual offline pip plan/download followed by wheelhouse receipt controls."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import zipfile
from examples.wheel_dependency_replay import wheel
from examples.wheel_tag_replay import write_variant

ROOT=Path(__file__).resolve().parents[1]
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()


def replay():
    with TemporaryDirectory() as tmp:
        root=Path(tmp);pool=root/"pool";pool.mkdir()
        app=wheel(root,"packreceipt_demo_app","1.0","Requires-Dist: packreceipt_demo_dep>=1.0\n")
        dep=wheel(pool,"packreceipt_demo_dep","1.0","")
        contract=root/"approved.json"
        contract.write_text(json.dumps({"packreceipt-demo-app":{"version":"1.0","sha256":sha(app)},
                                        "packreceipt-demo-dep":{"version":"1.0","sha256":sha(dep)}}),encoding="utf8")
        pin=sha(contract)
        env={**{k:v for k,v in os.environ.items() if not k.startswith("PIP_")},"PIP_CONFIG_FILE":os.devnull,
             "PIP_NO_INDEX":"1","PIP_DISABLE_PIP_VERSION_CHECK":"1","PYTHONNOUSERSITE":"1"}
        common=["--no-index","--no-cache-dir","--only-binary=:all:","--find-links",str(pool)]
        report=root/"plan.json"
        def pip(*args):
            result=subprocess.run([sys.executable,"-m","pip",*map(str,args)],env=env,cwd=root,capture_output=True,timeout=60)
            if result.returncode:raise RuntimeError("offline pip operation failed")
        pip("install","--dry-run","--ignore-installed",*common,"--report",report,app)
        good=root/"good";good.mkdir()
        pip("download",*common,"--dest",good,app)
        if {p.name:sha(p) for p in good.iterdir()}!={app.name:sha(app),dep.name:sha(dep)}:
            raise RuntimeError("unexpected actual download")
        swapped=root/"swapped";shutil.copytree(good,swapped)
        with zipfile.ZipFile(dep) as archive:parts={n:archive.read(n) for n in archive.namelist()}
        record,=[n for n in parts if n.endswith(".dist-info/RECORD")]
        write_variant(swapped/dep.name,{**parts,"packreceipt_demo_dep/__init__.py":b"# different same-version payload\n"},record)
        missing=root/"missing";shutil.copytree(good,missing);(missing/dep.name).unlink()
        duplicate=root/"duplicate";shutil.copytree(good,duplicate)
        shutil.copyfile(dep,duplicate/dep.name.replace("-py3-","-1-py3-"))
        renamed=root/"renamed";shutil.copytree(good,renamed)
        (renamed/dep.name).rename(renamed/dep.name.replace("-1.0-","-2.0-"))
        renamed_tag=root/"renamed-tag";shutil.copytree(good,renamed_tag)
        (renamed_tag/dep.name).rename(renamed_tag/dep.name.replace("-py3-none-any","-cp311-none-any"))
        before_report=report.read_bytes();before_contract=contract.read_bytes()
        cases=[("approved",good,0,[],[],[],[]),("post_plan_substitution",swapped,1,[],[],["packreceipt-demo-dep"],[]),
               ("missing_wheel",missing,1,["packreceipt-demo-dep"],[],[],[]),
               ("duplicate_distribution",duplicate,1,[],[],[],["packreceipt-demo-dep"]),
               ("renamed_version",renamed,1,[],["packreceipt-demo-dep"],[],[]),
               ("renamed_platform_tag",renamed_tag,1,[],[],[],[])]
        output={}
        for name,folder,status,missing_names,version,digest,dupes in cases:
            before={p.name:sha(p) for p in folder.iterdir()}
            run=subprocess.run([sys.executable,"-S","-B","-m","packreceipt","pip-plan-review",str(contract),str(report),
                                "--require-contract-sha256",pin,"--wheelhouse",str(folder)],cwd=ROOT,capture_output=True,timeout=30)
            if run.returncode!=status:raise RuntimeError("wheelhouse verdict mismatch")
            result=json.loads(run.stdout);got=result["wheelhouse"]
            if not result["plan_matched"] or got["matched"]!=(status==0) or (
                got["missing"],got["version_changed"],got["sha256_changed"],got["duplicate_distributions"])!=(missing_names,version,digest,dupes):
                raise RuntimeError("unexpected wheelhouse evidence")
            if got["plan_filename_changed"]!=(["packreceipt-demo-dep"] if name in ("renamed_version","renamed_platform_tag") else []):
                raise RuntimeError("unexpected plan filename verdict")
            if before!={p.name:sha(p) for p in folder.iterdir()}:raise RuntimeError("wheelhouse modified")
            output[name]={"plan_matched":result["plan_matched"],"matched":result["matched"],"file_count":got["file_count"],
                          "missing":got["missing"],"version_changed":got["version_changed"],"sha256_changed":got["sha256_changed"],
                          "duplicate_distributions":got["duplicate_distributions"],"plan_filename_changed":got["plan_filename_changed"]}
        if before_report!=report.read_bytes() or before_contract!=contract.read_bytes():raise RuntimeError("input evidence modified")
        return {"cases":output,"actual_pip_download":True,"network_index_used":False,"candidate_code_executed":False}


if __name__=="__main__":
    print(json.dumps(replay(),sort_keys=True,indent=2))
