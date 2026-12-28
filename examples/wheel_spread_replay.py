"""Native offline pip replay of distinct archive files sharing a library destination."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from examples.wheel_tag_replay import write_variant
from packreceipt.wheel_review import inspect

DIST="packreceipt_spread_demo-1.0"
META=DIST+".dist-info/"
DATA=DIST+".data/"
F="packreceipt_spread_demo/witness.txt"
def wheel(path,extra):
    parts={META+"METADATA":b"Metadata-Version: 2.4\nName: packreceipt-spread-demo\nVersion: 1.0\n",
           META+"WHEEL":b"Wheel-Version: 1.0\nRoot-Is-Purelib: true\nTag: py3-none-any\n",
           META+"RECORD":b"",**extra}
    write_variant(path,parts,META+"RECORD")

def replay():
    cases={
        "distinct":({F:b"root",DATA+"purelib/packreceipt_spread_demo/other.txt":b"other"},True,2),
        "root_purelib":({F:b"root",DATA+"purelib/"+F:b"spread"},False,1),
        "root_platlib":({F:b"root",DATA+"platlib/"+F:b"spread"},False,1),
        "purelib_platlib":({DATA+"purelib/"+F:b"pure",DATA+"platlib/"+F:b"plat"},False,1),
        "identical_bytes":({F:b"same",DATA+"purelib/"+F:b"same"},False,1),
    }
    results={}
    env={**{k:v for k,v in os.environ.items() if not k.startswith("PIP_")},"PIP_CONFIG_FILE":os.devnull,
         "PIP_NO_INDEX":"1","PIP_DISABLE_PIP_VERSION_CHECK":"1","PYTHONNOUSERSITE":"1"}
    with TemporaryDirectory() as tmp:
        root=Path(tmp)
        for name,(files,wanted,installed_count) in cases.items():
            folder=root/name;folder.mkdir();whl=folder/(DIST+"-py3-none-any.whl")
            wheel(whl,files)
            pin=hashlib.sha256(whl.read_bytes()).hexdigest()
            old=inspect(whl,True)
            assert old["matched"],old
            cli=subprocess.run([sys.executable,"-S","-B","-m","packreceipt","wheel-review",str(whl),"--require-universal","--require-coinstalled-libs"],cwd=Path(__file__).resolve().parents[1],capture_output=True,timeout=20)
            assert cli.returncode==int(not wanted),(name,cli.stdout,cli.stderr)
            check=json.loads(cli.stdout)["checks"]["coinstalled_library_paths"]
            assert check["matched"]==wanted and check["distinct_projected_files"]==installed_count+3,check
            installed=folder/"installed"
            run=subprocess.run([sys.executable,"-m","pip","install","--no-index","--no-deps","--no-cache-dir","--no-compile",
                "--target",str(installed),str(whl)],capture_output=True,env=env,cwd=folder,timeout=60)
            assert run.returncode==0,(name,run.stdout,run.stderr)
            actual=sorted((installed/"packreceipt_spread_demo").glob("*.txt"))
            assert len(actual)==installed_count,(name,actual)
            assert all(p.read_bytes() in set(files.values()) for p in actual)
            assert hashlib.sha256(whl.read_bytes()).hexdigest()==pin
            results[name]={"archive_record_and_tags_pass":True,"pip_exit":run.returncode,"archive_library_inputs":len(files),
                "unique_installed_library_files":len(actual),"projection_match":check["matched"]}
    return {"cases":results,"candidate_code_executed":False,"network_index_used":False}
if __name__=="__main__":print(json.dumps(replay(),sort_keys=True,indent=2))
