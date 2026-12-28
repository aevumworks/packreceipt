"""Pinned public OpenCV ARM64 wheel calibration. Input files only; no install."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import zipfile

ROOT=Path(__file__).resolve().parents[1]
PINS={
    "opencv_python-5.1.0.95-cp37-abi3-win_arm64.whl":("1c6714e81ddae43726cfd438eb8ae025585f35852e71e9e474620c2eafed71be",15819422),
    "opencv_python_headless-5.1.0.95-cp37-abi3-win_arm64.whl":("a508c7c30815ccb5990d15427daf1397e33c850d8aab6efc3a5eaff035bebc80",15631616),
}
def digest(stream,limit):
    h=hashlib.sha256();n=0
    while chunk:=stream.read(1024*1024):
        n+=len(chunk)
        if n>limit:raise ValueError("byte budget")
        h.update(chunk)
    return h.hexdigest(),n

def run(folder):
    paths=[folder/n for n in PINS]
    inputs=[]
    for p in paths:
        with p.open("rb") as f:observed=digest(f,PINS[p.name][1])
        if observed!=PINS[p.name]:raise ValueError("public artifact pin mismatch")
        with zipfile.ZipFile(p) as z:
            members=z.infolist()
            inputs.append({"filename":p.name,"sha256":observed[0],"bytes":observed[1],
                           "expanded_bytes":sum(i.file_size for i in members),
                           "largest_member_bytes":max(i.file_size for i in members),"members":len(members)})
    def cli(paths,args,expected):
        cmd=[sys.executable,"-S","-B","-m","packreceipt","wheel-set-review",*args,*map(str,paths)]
        r=subprocess.run(cmd,cwd=ROOT,capture_output=True,timeout=60)
        if r.returncode!=expected:raise ValueError((r.returncode,r.stderr.decode()))
        return json.loads(r.stdout) if r.stdout else None
    cli(paths,[],2)
    for p in paths:
        result=cli([p],["--max-member-mib","64"],0)
        assert result["coverage_complete"] and result["wheels"][0]["record_matches"]
    result=cli(paths,["--max-member-mib","64"],1)
    assert result==cli(list(reversed(paths)),["--max-member-mib","64"],1)
    with zipfile.ZipFile(paths[0]) as a,zipfile.ZipFile(paths[1]) as b:
        # Direct independent archive member comparison, not the RECORD hashes.
        shared=set(a.namelist())&set(b.namelist())
        changed=[]
        for name in sorted(shared):
            with a.open(name) as x,b.open(name) as y:
                if digest(x,64*1024*1024)!=digest(y,64*1024*1024):changed.append(name)
        assert {c["destination"] for c in result["same_destination"]}==shared
    assert result["coverage_complete"] and len(shared)==41 and len(changed)==3
    return {"inputs":inputs,"default_limit_exit":2,"raised_limit_mib":64,"individual_exit":0,
            "pair_exit":1,"projected_inputs":result["library_archive_files"],
            "distinct_paths":result["distinct_projected_files"],"shared_paths":len(shared),
            "byte_identical_shared_paths":len(shared)-len(changed),"different_shared_paths":changed,
            "no_install_or_import":True,"no_network_in_replay":True}
if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1]).resolve()),sort_keys=True,indent=2))
