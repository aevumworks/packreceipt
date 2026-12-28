"""Actual pip --target can remove a sibling distribution's shared namespace."""
import hashlib
import importlib.metadata
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from packreceipt.wheel_target_review import review
from packreceipt.pip_target_review import review as set_review

PINS = {
    "google_auth-2.63.7-py3-none-any.whl":
        "f16b9bebc3ce358cbc1196d2ce052c8aad0742a0ab869ec07f85de586abb6058",
    "google_genai-3.12.0-py3-none-any.whl":
        "5e4568139b26829212b5925462a3d3d17d76f68958289b44575a9c80fb01103c",
}


def replay(wheels):
    wheels = [Path(wheels).resolve()/n for n in PINS]
    for p in wheels:
        assert hashlib.sha256(p.read_bytes()).hexdigest()==PINS[p.name]
    result=[]
    with tempfile.TemporaryDirectory() as tmp:
        container=Path(tmp).resolve()
        contract=container/"approved.json"
        approval={"google-auth":{"version":"2.63.7","sha256":PINS[wheels[0].name]},
                  "google-genai":{"version":"3.12.0","sha256":PINS[wheels[1].name]}}
        contract.write_text(json.dumps(approval,sort_keys=True),encoding="utf-8")
        pin=hashlib.sha256(contract.read_bytes()).hexdigest()
        root=container/"target"
        def install(items,upgrade=False):
            p=subprocess.run([sys.executable,"-m","pip","--isolated","--disable-pip-version-check",
                              "install","--no-index","--no-deps","--no-compile","--target",str(root),
                              *(["--upgrade"] if upgrade else []),*[str(x) for x in items]],
                             capture_output=True,check=True,timeout=60)
            return p.returncode
        def observe(label,code):
            reports={}
            for w in wheels:
                r=review(w,PINS[w.name],root)
                reports[w.name]={"matched":r["matched"],"payload_members":r["payload_members"],
                                 "metadata_members":r["metadata_members"],
                                 "missing_payload":sum(x["group"]=="payload" and x["status"]=="missing" for x in r["issues"]),
                                 "metadata_roster_matches":r["expected_roster"]==r["observed_roster"]}
            whole=set_review(contract,pin,wheels[0].parent,root)
            assert whole["wheelhouse"]["matched"] and whole["metadata_roster_matches"]
            assert whole["matched"]==all(x["matched"] for x in reports.values())
            result.append({"stage":label,"pip_exit":code,"full_target_set_matched":whole["matched"],
                           "installed_metadata":sorted((d.metadata["Name"],d.version) for d in importlib.metadata.distributions(path=[str(root)])),
                           "receipts":reports})
        observe("both_initial",install(wheels))
        observe("auth_only_upgrade",install(wheels[:1],True))
        # The prior target is never used as a repair destination by the
        # verifier. Rebuild in a different folder and review both again.
        root=Path(tmp).resolve()/"new-target"
        observe("both_rebuilt",install(wheels))
    assert all(x["matched"] for x in result[0]["receipts"].values())
    assert all(x["matched"] for x in result[2]["receipts"].values())
    assert result[1]["receipts"][wheels[0].name]["matched"]
    absent=result[1]["receipts"][wheels[1].name]
    assert not absent["matched"] and absent["metadata_roster_matches"] and absent["missing_payload"]>0
    assert result[0]["installed_metadata"]==result[1]["installed_metadata"]==result[2]["installed_metadata"]
    return {"pip_version":importlib.metadata.version("pip"),"stages":result}


if __name__=="__main__":
    print(json.dumps(replay(sys.argv[1]),sort_keys=True,indent=2))
