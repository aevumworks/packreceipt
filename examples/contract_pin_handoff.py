"""Exercise the distinct approved-plan, output-content and transfer receipts."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

BATCH_COMMIT = "12b7925dfa572c8751cc1f6447f0834ac3da1bc5"
ROOT = Path(__file__).resolve().parents[1]


def digest(data):
    return hashlib.sha256(data).hexdigest()


def replay(batch):
    batch = batch.resolve()
    def git(*args):
        return subprocess.check_output(["git","-C",str(batch),*args],text=True,timeout=30).strip()
    if git("rev-parse","HEAD") != BATCH_COMMIT or git("status","--porcelain"):
        raise ValueError("expected exact clean approved BatchReceipt checkout")
    with TemporaryDirectory(prefix="contract-pin-handoff-") as tmp:
        root = Path(tmp).resolve()
        approved, stale = root/"approved.json",root/"stale.json"
        correct, wrong = b'{"v":11}',b'{"v":22}'
        def contract(include):
            art = {"path":"payload.json","kind":"json"}
            if include:
                art["expected_sha256"] = digest(correct)
            return json.dumps({"version":1,"inputs":[{"id":"input","artifacts":[art]}]}).encode()
        approved.write_bytes(contract(True))
        stale.write_bytes(contract(False))
        pin = digest(approved.read_bytes())
        marker = root/"producer-marker"
        def run(plan, name, contents, pinned):
            stage = root/name
            code = ("from pathlib import Path;import sys;Path(sys.argv[1]).touch();"
                    f"Path(sys.argv[2],'payload.json').write_bytes({contents!r})")
            command = [sys.executable,"-B",str(batch/"batchreceipt.py"),"--contract",str(plan),
                       "--stage",str(stage),"--exact-stage"]
            if pinned:
                command += ["--require-contract-sha256",pin]
            result = subprocess.run(command+["--",sys.executable,"-c",code,str(marker),"{out}"],
                                    capture_output=True,text=True,timeout=30)
            return result.returncode,json.loads(result.stdout),stage
        def pack(*args):
            return subprocess.run([sys.executable,"-B","-m","packreceipt",*map(str,args)],
                                  cwd=ROOT,capture_output=True,text=True,timeout=30)
        def frozen_transfer(name, plan, stage, report, mutate=False):
            # Keep evidence outside the exact producer stage, then freeze a
            # separate complete delivery bundle. This is synthetic local data.
            sent = root/(name+"-sent")
            sent.mkdir()
            shutil.copytree(stage,sent/"artifacts")
            shutil.copyfile(plan,sent/"contract.json")
            (sent/"acceptance.json").write_text(json.dumps(report),encoding="utf-8")
            manifest=root/(name+"-manifest.json")
            scan=pack("scan",sent,"--out",manifest)
            if scan.returncode:
                raise RuntimeError(scan.stderr)
            received=root/(name+"-received")
            shutil.copytree(sent,received)
            if mutate:
                (received/"artifacts"/"payload.json").write_bytes(wrong)
            result=pack("verify",manifest,received,"--html",root/(name+".html"),
                        "--json",root/(name+"-comparison.json"))
            if (sent/"artifacts"/"payload.json").read_bytes() != (stage/"payload.json").read_bytes():
                raise RuntimeError("sender changed")
            return result.returncode

        # Diagnostic only: show that a receipt of wrong bytes faithfully
        # verifies a wrong package. This is not an approved publication.
        old, old_report, old_stage = run(stale,"stale-run",wrong,False)
        if old != 0:
            raise RuntimeError("stale plan control failed")
        stale_transfer = frozen_transfer("stale",stale,old_stage,old_report)
        marker.unlink()
        refused, _, missing_stage = run(stale,"refused",wrong,True)
        blocked_before_launch = refused==2 and not marker.exists() and not missing_stage.exists()
        invalid, invalid_report,_ = run(approved,"invalid-output",wrong,True)
        good, good_report, good_stage = run(approved,"approved-output",correct,True)
        if good != 0 or good_report.get("contract_sha256") != pin:
            raise RuntimeError("approved output control failed")
        transferred = frozen_transfer("good",approved,good_stage,good_report)
        changed = frozen_transfer("altered",approved,good_stage,good_report,True)
        if (stale_transfer!=0 or not blocked_before_launch or invalid!=1
                or invalid_report.get("contract_sha256")!=pin
                or invalid_report["retry_candidates"]!=["input"]
                or transferred!=0 or changed!=1
                or approved.read_bytes()!=contract(True)):
            raise RuntimeError("unexpected gate outcome")
        return {"batch_source":BATCH_COMMIT,
                "stale_without_pin":{"batch":old,"pack_transfer":stale_transfer},
                "stale_with_pin":{"batch":refused,"producer_not_launched":blocked_before_launch},
                "approved_plan_wrong_output":{"batch":invalid,"retry":invalid_report["retry_candidates"]},
                "approved_plan_correct_output":{"batch":good,"pack_transfer":transferred},
                "changed_receiver_after_freeze":{"pack_transfer":changed}}


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--batch-checkout",required=True,type=Path)
    a=p.parse_args()
    print(json.dumps(replay(a.batch_checkout),indent=2))
