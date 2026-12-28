"""Pinned real public OpenCV wheels: pip dry-run plus selected delivery gate."""
import json
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
from examples.public_opencv_wheel_set_replay import PINS,digest
from examples.pip_plan_library_replay import report,cli

def replay(folder):
    inputs=[]
    for name,(pin,length) in PINS.items():
        p=folder/name
        with p.open("rb") as f:
            if digest(f,length)!=(pin,length):raise ValueError("public artifact pin mismatch")
        inputs.append(p)
    results={}
    with TemporaryDirectory() as tmp:
        root=Path(tmp)
        for label,selected in (("single",inputs[:1]),("pair",inputs)):
            current=root/label;current.mkdir();house=current/"wheels";house.mkdir()
            files=[];approved={}
            for origin in selected:
                p=house/origin.name;shutil.copyfile(origin,p)
                name=origin.name.split("-")[0].replace("_","-")
                approved[name]={"version":"5.1.0.95","sha256":PINS[origin.name][0]}
                files.append(p)
            contract=current/"approved.json";contract.write_text(json.dumps(approved,sort_keys=True),encoding="utf8")
            obs=current/"report.json"
            report(files,obs,("--platform","win_arm64","--implementation","cp","--python-version","3.12","--abi","abi3"))
            old=cli(contract,obs,house,[],0)
            result=cli(contract,obs,house,["--require-coinstalled-libs","--max-member-mib","64"],int(label=="pair"))
            check=result["library_projection"]
            assert old["matched"] and result["plan_matched"] and result["wheelhouse"]["matched"] and check["coverage_complete"]
            assert len(check["same_destination"])== (41 if label=="pair" else 0)
            results[label]={"plan":True,"wheelhouse":True,"library":check["matched"],"collisions":len(check["same_destination"]),
                "selected_wheels":len(files)}
    return {"cases":results,"native_pip_dry_run":True,"target":"CPython 3.12 Windows ARM64 abi3",
            "dependencies_resolved":False,"no_network_index":True,"no_install_or_import":True}
if __name__=="__main__":
    print(json.dumps(replay(Path(sys.argv[1]).resolve()),sort_keys=True,indent=2))
