"""Actual offline pip resolution of synthetic wheel declaration variants."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from examples.wheel_tag_replay import write_variant
from packreceipt.wheel_review import inspect

REQ="packreceipt_demo_dep==1.0"
APPROVED={"requires_python":">=3.10","requires_dist":[REQ],"provides_extra":["demo"]}


def wheel(folder,name,version,fields):
    prefix=f"{name}-{version}.dist-info/"
    meta="Metadata-Version: 2.4\nName: "+name+"\nVersion: "+version+"\n"+fields+"\n"
    path=folder/f"{name}-{version}-py3-none-any.whl"
    parts={name+"/__init__.py":b"# benign fictional package\n",
           prefix+"METADATA":meta.encode("ascii"),
           prefix+"WHEEL":b"Wheel-Version: 1.0\nRoot-Is-Purelib: true\nTag: py3-none-any\n",
           prefix+"RECORD":b""}
    write_variant(path,parts,prefix+"RECORD")
    return path


def replay():
    results={}
    with TemporaryDirectory() as tmp:
        root=Path(tmp);pool=root/"pool";pool.mkdir()
        for version in ("1.0","2.0"):wheel(pool,"packreceipt_demo_dep",version,"")
        contract=root/"contract.json";contract.write_text(json.dumps(APPROVED),encoding="utf8")
        pin=hashlib.sha256(contract.read_bytes()).hexdigest()
        env={**{k:v for k,v in os.environ.items() if not k.startswith("PIP_")},"PIP_CONFIG_FILE":os.devnull,"PIP_NO_INDEX":"1",
             "PIP_DISABLE_PIP_VERSION_CHECK":"1","PYTHONNOUSERSITE":"1"}
        cases={
            "approved":("Requires-Python: >=3.10\nRequires-Dist: "+REQ+"\nProvides-Extra: demo\n",True,"1.0"),
            "reordered":("Provides-Extra: demo\nRequires-Dist: "+REQ+"\nRequires-Python: >=3.10\n",True,"1.0"),
            "dependency_dropped":("Requires-Python: >=3.10\nProvides-Extra: demo\n",False,None),
            "version_changed":("Requires-Python: >=3.10\nRequires-Dist: packreceipt_demo_dep==2.0\nProvides-Extra: demo\n",False,"2.0"),
            "marker_disabled":("Requires-Python: >=3.10\nRequires-Dist: "+REQ+"; python_version < '1'\nProvides-Extra: demo\n",False,None),
            "extra_changed":("Requires-Python: >=3.10\nRequires-Dist: "+REQ+"\nProvides-Extra: other\n",False,"1.0"),
            "python_changed":("Requires-Python: >=3.9\nRequires-Dist: "+REQ+"\nProvides-Extra: demo\n",False,"1.0"),
        }
        for name,(fields,wanted,dependency) in cases.items():
            folder=root/name;folder.mkdir();path=wheel(folder,"packreceipt_demo_app","1.0",fields)
            before=path.read_bytes()
            old=inspect(path,True);new=inspect(path,True,dependency_contract=contract,dependency_pin=pin)
            if not old["matched"] or new["matched"]!=wanted:raise RuntimeError("unexpected receipt")
            report=folder/"pip-report.json"
            run=subprocess.run([sys.executable,"-m","pip","install","--dry-run","--ignore-installed",
                "--no-index","--no-cache-dir","--only-binary=:all:","--find-links",str(pool),
                "--report",str(report),str(path)],env=env,cwd=folder,capture_output=True,timeout=60)
            if run.returncode!=0:raise RuntimeError("native offline pip resolution failed: "+run.stderr.decode(errors="replace"))
            selected={i["metadata"]["name"].replace("-","_"):i["metadata"]["version"]
                      for i in json.loads(report.read_text(encoding="utf8"))["install"]}
            if selected.get("packreceipt_demo_dep")!=dependency or selected.get("packreceipt_demo_app")!="1.0":
                raise RuntimeError("unexpected native resolver plan")
            if path.read_bytes()!=before:raise RuntimeError("wheel modified")
            results[name]={"existing_checks_match":old["matched"],"dependency_contract_matches":new["matched"],
                           "pip_exit":run.returncode,"selected_dependency_version":dependency}
    return {"cases":results,"network_index_used":False,"candidate_code_executed":False}


if __name__=="__main__":
    print(json.dumps(replay(),sort_keys=True,indent=2))
