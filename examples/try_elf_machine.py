"""Install-free wheel machine-header trial (invented, non-executable payloads)."""
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory

from examples.wheel_tag_replay import write_variant

ROOT=Path(__file__).resolve().parents[1]
def header(machine):
    b=bytearray(64);b[:7]=b"\x7fELF\x02\x01\x01"
    struct.pack_into("<H",b,18,machine);struct.pack_into("<I",b,20,1);struct.pack_into("<H",b,52,64)
    return bytes(b)
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def trial():
    verdicts=[]
    specs=[
      ("x86_match","x86_64","x86_64",{"fixture/lib.so":header(62)},0),
      ("arm_match","aarch64","aarch64",{"fixture/lib.so":header(183)},0),
      ("arm_relabelled_x86","x86_64","x86_64",{"fixture/lib.so":header(183)},1),
      ("wrong_declared_target","aarch64","x86_64",{"fixture/lib.so":header(62)},1),
      ("mixed_hidden_elf","x86_64","x86_64",{"fixture/lib.so":header(62),"fixture/helper":header(183)},1),
      ("nonelf_shared_object","x86_64","x86_64",{"fixture/lib.so":b"not elf"},1),
      ("no_elf","x86_64","x86_64",{"fixture/note.txt":b"no ELF"},1),
      ("truncated_header","x86_64","x86_64",{"fixture/lib.so":b"\x7fELF"},2),
    ]
    with TemporaryDirectory(prefix="packreceipt-elf-trial-") as tmp:
        for label,declared,expected,payload,code in specs:
            folder=Path(tmp)/label;folder.mkdir()
            stem="fixture-1.0";metadata=stem+".dist-info/WHEEL";record=stem+".dist-info/RECORD"
            tag="cp312-cp312-manylinux_2_17_"+declared
            path=folder/(stem+"-"+tag+".whl")
            parts={metadata:f"Wheel-Version: 1.0\nRoot-Is-Purelib: false\nTag: {tag}\n".encode(),record:b"",**payload}
            write_variant(path,parts,record);before=sha(path)
            cmd=[sys.executable,"-S","-B","-m","packreceipt","wheel-review",str(path)]
            prior=subprocess.run(cmd,cwd=ROOT,capture_output=True,timeout=15)
            assert prior.returncode==0 and json.loads(prior.stdout)["matched"]
            actual=subprocess.run(cmd+["--require-elf64-machine",expected],cwd=ROOT,capture_output=True,timeout=15)
            assert actual.returncode==code,(label,actual.stderr)
            if code==2:
                assert not actual.stdout;issues=None
            else:
                receipt=json.loads(actual.stdout)
                assert receipt["matched"]==(code==0)
                assert receipt["checks"]["record"]["matched"] and receipt["checks"]["compatibility"]["matched"]
                issues=[v["status"] for v in receipt["checks"]["elf64_machine"]["issues"]]
            assert sha(path)==before
            verdicts.append({"case":label,"prior_self_check_exit":0,"elf_review_exit":code,"issues":issues})
    return {"trial_ok":True,"verdict_count":2*len(verdicts),"cases":verdicts,"installed_or_executed_packages":0}
if __name__=="__main__":print(json.dumps(trial(),sort_keys=True))
