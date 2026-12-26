"""Native Git LFS pointer, batch identity gate, and frozen transfer receipt."""
import argparse
from pathlib import Path
import hashlib
import json
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

from examples.lfs_payload_review import parse_pointer,review

BATCH_COMMIT="10ded3d3fd1faeac97030244428df66e932e62cf"
ROOT=Path(__file__).resolve().parents[1]


def replay(batch):
    batch=batch.resolve()
    def git(*args):
        return subprocess.check_output(["git","-C",str(batch),*args],
                                       text=True,timeout=30).strip()
    if git("rev-parse","HEAD")!=BATCH_COMMIT or git("status","--porcelain"):
        raise ValueError("expected exact clean BatchReceipt development checkout")
    with TemporaryDirectory() as tmp:
        root=Path(tmp).resolve()
        correct,wrong,pointer=[root/n for n in ("correct.bin","wrong.bin","approved.pointer")]
        correct.write_bytes(bytes(range(256))*16)
        wrong.write_bytes(bytes(reversed(range(256)))*16)
        pointer.write_bytes(subprocess.check_output(["git","lfs","pointer",f"--file={correct}"],
                                                    stderr=subprocess.PIPE,timeout=30))
        subprocess.run(["git","lfs","pointer","--check","--strict",f"--file={pointer}"],
                       check=True,capture_output=True,timeout=30)
        digest,expected_size=parse_pointer(pointer.read_bytes())
        assert digest==hashlib.sha256(correct.read_bytes()).hexdigest() and expected_size==4096
        plain,strict=root/"plain.json",root/"strict.json"
        for contract,known in ((plain,False),(strict,True)):
            art={"path":"asset.bin","kind":"nonempty"}
            if known: art["expected_sha256"]=digest
            contract.write_text(json.dumps({"version":1,"inputs":[{"id":"asset","artifacts":[art]}]}))

        def run_batch(contract,stage,src):
            p=subprocess.run([sys.executable,"-B",str(batch/"batchreceipt.py"),"--contract",str(contract),
                "--stage",str(stage),"--exact-stage","--",sys.executable,"-c",
                "from pathlib import Path;import shutil,sys;shutil.copyfile(sys.argv[1],Path(sys.argv[2])/'asset.bin')",
                str(src),"{out}"],capture_output=True,text=True,timeout=30)
            return p.returncode,json.loads(p.stdout)

        rows=[]
        for name,src,expected,status in (("pointer",pointer,1,"unhydrated_pointer"),
                                         ("same_size_wrong",wrong,1,"digest_mismatch"),
                                         ("materialized",correct,0,"match")):
            stage=root/("strict-"+name)
            old,old_report=run_batch(plain,root/("plain-"+name),src)
            code,report=run_batch(strict,stage,src)
            assert old==0 and old_report["producer_exit"]==0
            assert code==expected and report["producer_exit"]==0
            verdict=review(pointer,stage/"asset.bin")
            assert verdict["status"]==status
            rows.append({"case":name,"bytes":verdict["observed_bytes"],"presence_gate":old,
                         "known_byte_gate":code,"lfs_review":status})
        # Freeze only the approved successful stage, then independently verify a transfer.
        accepted=root/"strict-materialized"
        receipt=root/"approved.json"
        subprocess.run([sys.executable,"-B","-m","packreceipt","scan",str(accepted),
                        "--out",str(receipt)],cwd=ROOT,check=True,capture_output=True,timeout=30)
        received=root/"received";shutil.copytree(accepted,received)
        def verify(label):
            return subprocess.run([sys.executable,"-B","-m","packreceipt","verify",str(receipt),
                 str(received),"--html",str(root/(label+".html"))],cwd=ROOT,capture_output=True,timeout=30).returncode
        good=verify("correct")
        shutil.copyfile(wrong,received/"asset.bin")
        modified=verify("modified")
        assert good==0 and modified==1
        assert hashlib.sha256((accepted/"asset.bin").read_bytes()).hexdigest()==digest
        return {"git_lfs":subprocess.check_output(["git","lfs","version"],text=True).strip(),
                "batch_source":BATCH_COMMIT,"cases":rows,"frozen_transfer":{"correct":good,"modified":modified}}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--batch-checkout",required=True,type=Path)
    a=p.parse_args()
    print(json.dumps(replay(a.batch_checkout),indent=2))
