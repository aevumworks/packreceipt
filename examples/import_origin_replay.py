"""Install a tiny original fixture wheel offline; compare actual runtime origin."""
import base64,csv,hashlib,io,json,os,subprocess,sys,tempfile,zipfile
from pathlib import Path
from packreceipt.import_origin_review import review,compile_contract
NAME="receipt_import_fixture"
PAYLOAD=b"VALUE='approved'\n"
def replay():
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp).resolve();project=root/"project";project.mkdir();installed=root/"installed"
        wheel=root/(NAME+"-1.0-py3-none-any.whl");info=NAME+"-1.0.dist-info"
        parts={NAME+"/__init__.py":PAYLOAD,info+"/METADATA":f"Metadata-Version: 2.1\nName: {NAME}\nVersion: 1.0\n".encode(),
               info+"/WHEEL":b"Wheel-Version: 1.0\nGenerator: fixture\nRoot-Is-Purelib: true\nTag: py3-none-any\n"}
        rec=io.StringIO(newline="");w=csv.writer(rec,lineterminator="\n")
        for name,data in parts.items():w.writerow((name,"sha256="+base64.urlsafe_b64encode(hashlib.sha256(data).digest()).decode().rstrip("="),len(data)))
        w.writerow((info+"/RECORD","",""));parts[info+"/RECORD"]=rec.getvalue().encode()
        with zipfile.ZipFile(wheel,"w") as archive:
            for name,data in parts.items():archive.writestr(name,data)
        env=dict(os.environ,PIP_NO_INDEX="1",PIP_DISABLE_PIP_VERSION_CHECK="1",PYTHONNOUSERSITE="1")
        subprocess.run([sys.executable,"-m","pip","install","--no-index","--no-deps","--target",str(installed),str(wheel)],check=True,timeout=40,env=env,capture_output=True)
        c=root/"contract.json";built=compile_contract(wheel,hashlib.sha256(wheel.read_bytes()).hexdigest(),NAME,1,c)
        pin=built["contract_sha256"];assert json.loads(c.read_bytes())["sha256"]==hashlib.sha256(PAYLOAD).hexdigest();rows=[]
        for kind in ("clean","identical_shadow","different_shadow","namespace_portion"):
            shadow=project/(NAME+".py")
            if kind=="identical_shadow":shadow.write_bytes(PAYLOAD)
            if kind=="different_shadow":shadow.write_bytes(b"VALUE='changed'\n")
            if kind=="namespace_portion":shadow.unlink();(project/NAME).mkdir()
            actual=json.loads(subprocess.check_output([sys.executable,"-I","-S","-B","-c",
                "import sys,json;sys.path[:0]=sys.argv[1:];import receipt_import_fixture as f;print(json.dumps([f.__file__,f.VALUE]))",str(project),str(installed)],env=env,timeout=15))
            actual_path=Path(actual[0]);expected_root=1 if actual_path.is_relative_to(installed) else 0
            observed=review(c,pin,[project,installed]);assert observed["observed"]["root_index"]==expected_root
            rows.append({"case":kind,"install_exit":0,"runtime_root":expected_root,"runtime_value":actual[1],"matched":observed["matched"]})
        assert [r["matched"] for r in rows]==[True,False,False,True]
        return rows
if __name__=="__main__":print(json.dumps(replay(),indent=2,sort_keys=True))
