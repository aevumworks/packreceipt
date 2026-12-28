"""Dependency-free wheel import-provenance trial, no package installation or execution."""
import hashlib,json,subprocess,sys
from pathlib import Path
from tempfile import TemporaryDirectory
from examples.wheel_tag_replay import write_variant

ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def trial():
    results=[]
    with TemporaryDirectory(prefix="packreceipt-import-trial-") as tmp:
        root=Path(tmp).resolve();early=root/"project";late=root/"installed";early.mkdir();late.mkdir()
        pkg="fixture_receipt";info="fixture_receipt-1.0.dist-info"
        payload=b"raise RuntimeError('must not execute trial payload')\n"
        wheel=root/"fixture_receipt-1.0-py3-none-any.whl";record=info+"/RECORD"
        parts={pkg+"/__init__.py":payload,info+"/METADATA":b"Metadata-Version: 2.1\nName: fixture_receipt\nVersion: 1.0\n",
               info+"/WHEEL":b"Wheel-Version: 1.0\nRoot-Is-Purelib: true\nTag: py3-none-any\n",record:b""}
        write_variant(wheel,parts,record);wheel_pin=sha(wheel);contract=root/"approved.json"
        base=[sys.executable,"-S","-B","-m","packreceipt"]
        def invoke(name,args,expected):
            p=subprocess.run(base+args,cwd=ROOT,capture_output=True,timeout=15)
            assert p.returncode==expected,(name,p.returncode,p.stderr)
            result=json.loads(p.stdout) if p.stdout else None
            results.append({"case":name,"exit":p.returncode,"matched":result.get("matched") if result else None})
            return result
        def compile_cmd(pin):
            return ["wheel-import-contract",str(wheel),"--require-approved-sha256",pin,"--module",pkg,"--root-index","1","--out",str(contract)]
        invoke("wrong_wheel_pin",compile_cmd("0"*64),2);assert not contract.exists()
        compiled=invoke("approved_wheel",compile_cmd(wheel_pin),0)
        contract_pin=sha(contract);assert compiled["contract_sha256"]==contract_pin
        invoke("refuse_overwrite",compile_cmd(wheel_pin),2);assert sha(contract)==contract_pin
        installed=late/pkg;installed.mkdir();entry=installed/"__init__.py";entry.write_bytes(payload)
        def review_cmd(pin=contract_pin):
            return ["import-origin-review",str(contract),"--require-contract-sha256",pin,"--root",str(early),"--root",str(late)]
        invoke("approved_binding",review_cmd(),0)
        shadow=early/(pkg+".py");shadow.write_bytes(payload)
        got=invoke("identical_byte_shadow",review_cmd(),1);assert got["observed"]["sha256"]==got["expected"]["sha256"]
        shadow.write_bytes(b"VALUE='different'\n");invoke("different_byte_shadow",review_cmd(),1)
        shadow.unlink();(early/pkg).mkdir();invoke("namespace_only_before_package",review_cmd(),0)
        invoke("wrong_contract_pin",review_cmd("0"*64),2)
        entry.unlink();invoke("missing_binding",review_cmd(),1)
        assert sha(wheel)==wheel_pin and sha(contract)==contract_pin
    return {"trial_ok":True,"verdict_count":len(results),"cases":results,"installed_packages":0,"executed_payloads":0}
if __name__=="__main__":print(json.dumps(trial(),sort_keys=True))
