"""Read approved public wheel hashes, install with pip offline, never import them."""
import argparse,hashlib,json,os,subprocess,sys,tempfile
from pathlib import Path
from packreceipt.import_origin_review import compile_contract,review

def replay(wheelhouse):
    pins=json.loads(Path(__file__).with_name("public-import-wheel-pins.json").read_text());results=[]
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp).resolve()
        for p in pins:
            wheel=wheelhouse/p["filename"];assert hashlib.sha256(wheel.read_bytes()).hexdigest()==p["sha256"]
            env=dict(os.environ,PIP_NO_INDEX="1",PIP_DISABLE_PIP_VERSION_CHECK="1",PYTHONNOUSERSITE="1")
            install=root/p["package"];early=root/(p["package"]+"-early");early.mkdir()
            subprocess.run([sys.executable,"-m","pip","install","--no-index","--no-deps","--no-compile","--target",str(install),str(wheel)],capture_output=True,check=True,timeout=60,env=env)
            contract=root/(p["package"]+".json");c=compile_contract(wheel,p["sha256"],p["package"],1,contract)
            accepted=review(contract,c["contract_sha256"],[early,install]);assert accepted["matched"]
            # Duplicate exact approved bytes in an earlier top-level module
            # path; review only reads it, does not execute it.
            (early/(p["package"]+".py")).write_bytes((install/c["member"]).read_bytes())
            shadow=review(contract,c["contract_sha256"],[early,install])
            assert not shadow["matched"] and shadow["expected"]["sha256"]==shadow["observed"]["sha256"]
            results.append({"package":p["package"],"version":p["version"],"wheel_sha256":p["sha256"],"approved_member":c["member"],"approved_file_sha256":accepted["expected"]["sha256"],"installed_match":True,"identical_byte_shadow_match":False})
    return results
if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument("wheelhouse",type=Path)
    print(json.dumps(replay(ap.parse_args().wheelhouse),sort_keys=True,indent=2))
