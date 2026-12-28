"""Install-free selected wheel ownership trial, with invented plan evidence only."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from examples.wheel_set_spread_replay import A,B,SHARED,wheel,spread

ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def trial():
    count=0
    def call(args,expected):
        nonlocal count
        p=subprocess.run([sys.executable,"-S","-B","-m","packreceipt",*map(str,args)],cwd=ROOT,capture_output=True,timeout=20)
        assert p.returncode==expected,(p.returncode,p.stdout,p.stderr)
        count+=1
        return json.loads(p.stdout) if p.stdout else None
    outcomes={}
    with TemporaryDirectory(prefix="packreceipt-ownership-") as tmp:
        root=Path(tmp)
        for name,payload,clash in (
            ("distinct",{spread(B,"receipt_demo_namespace/other.txt"):b"two"},False),
            ("different",{spread(B,SHARED):b"two"},True),
            ("identical",{spread(B,SHARED):b"one"},True)):
            case=root/name;case.mkdir();house=case/"selected wheels";house.mkdir()
            a=wheel(house,A,{SHARED:b"one"});b=wheel(house,B,payload)
            paths=[a,b]
            before={p.name:sha(p) for p in paths}
            approved=case/"approved.json";report=case/"fictional-plan.json"
            roster={n.replace("_","-"):{"version":"1.0","sha256":before[p.name]} for n,p in zip((A,B),paths)}
            approved.write_text(json.dumps(roster,sort_keys=True),encoding="utf8")
            report.write_text(json.dumps({"version":"1","install":[{"metadata":{"name":n,"version":"1.0"},
                "download_info":{"url":p.as_uri(),"archive_info":{"hashes":{"sha256":before[p.name]}}}}
                for n,p in zip((A,B),paths)]},sort_keys=True),encoding="utf8")
            pin=sha(approved)
            for p in paths:
                assert call(["wheel-review",p,"--require-coinstalled-libs"],0)["matched"]
            projected=call(["wheel-set-review",*paths],int(clash))
            base=["pip-plan-review",approved,report,"--require-contract-sha256",pin,"--wheelhouse",house]
            prior=call(base,0)
            combined=call(base+["--require-coinstalled-libs"],int(clash))
            assert prior["matched"] and combined["plan_matched"] and combined["wheelhouse"]["matched"]
            assert combined["library_projection"]==projected
            assert projected["coverage_complete"] and len(projected["same_destination"])==int(clash)
            assert {p.name:sha(p) for p in paths}==before and sha(approved)==pin
            outcomes[name]={"individual":True,"plan":True,"wheelhouse":True,"library":not clash,"collisions":int(clash)}
        # Replaced downloaded artifact cannot qualify for projection,
        # even if its new RECORD is internally valid.
        replacement=root/"replaced";shutil.copytree(house,replacement)
        wheel(replacement,B,{"new.txt":b"changed"})
        rejected=call(base[:-1]+[replacement,"--require-coinstalled-libs"],1)
        assert rejected["library_projection"]["status"]=="identity_gate_failed"
        call(["pip-plan-review",approved,report,"--require-coinstalled-libs","--wheelhouse",house],2)
        call(["pip-plan-review",approved,report,"--require-contract-sha256","0"*64,"--wheelhouse",house,"--require-coinstalled-libs"],2)
    return {"trial_ok":True,"verdict_count":count,"cases":outcomes,
            "substituted_wheel_exit":1,"missing_approval_pin_exit":2,"wrong_approval_pin_exit":2,
            "fictional_plan_evidence":True,"pip_install_or_resolver_invoked":False,"network_used":False}

if __name__=="__main__":print(json.dumps(trial(),sort_keys=True,indent=2))
