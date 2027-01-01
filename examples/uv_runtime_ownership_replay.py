"""Local, offline uv experiment. Creates disposable invented wheel fixtures."""
import hashlib,json,os,subprocess,sys,tempfile
from pathlib import Path
from examples.uv_runtime_fixture_wheels import wheel
from packreceipt.uv_runtime_review import review

def contract(names):
    return json.dumps({"schema":"uv-runtime-roster-v1","modules":{"fixture_"+n:[{"name":"dot-fixture-"+n,"version":"1.0"}] for n in names}},sort_keys=True).encode()

def run(uv="uv",capture=None):
    rows=[]
    with tempfile.TemporaryDirectory(prefix="runtime-roster-") as td:
        base=Path(td);root=base/"project";root.mkdir()
        env={k:v for k,v in os.environ.items() if not k.startswith("UV_") and k not in ("VIRTUAL_ENV","PYTHONPATH","CONDA_PREFIX")}
        env.update(UV_CACHE_DIR=str(base/"cache"),UV_PYTHON_DOWNLOADS="never",UV_PROJECT_ENVIRONMENT=str(root/".venv"))
        for n in ("alpha","beta"):wheel(root,"dot-fixture-"+n,"fixture_"+n)
        (root/"pyproject.toml").write_text('''[project]
name = "dot-ownership-fixture"
version = "0.0.0"
requires-python = ">=3.12"
dependencies = ["dot-fixture-alpha", "dot-fixture-beta"]
[tool.uv.sources]
dot-fixture-alpha = { path = "dot_fixture_alpha-1.0-py3-none-any.whl" }
dot-fixture-beta = { path = "dot_fixture_beta-1.0-py3-none-any.whl" }
''')
        def invoke(*args):
            return subprocess.run([uv,*args,"--offline","--no-index"],cwd=root,env=env,check=True,capture_output=True,timeout=30).stdout
        invoke("sync","--no-install-project","--python",sys.executable)
        py=root/".venv"/("Scripts/python.exe" if os.name=="nt" else "bin/python")
        for label,flags,names in [
            ("both",["--sync"],["alpha","beta"]),
            ("retained",["--sync"],["alpha"]),
            ("retained_read_only",[],["alpha"]),
            ("exact",["--sync","--exact"],["alpha"])]:
            if label=="retained":invoke("remove","dot-fixture-beta","--no-sync")
            raw=invoke("workspace","metadata","--locked",*flags)
            c=contract(names);r=review(c,raw,hashlib.sha256(c).hexdigest())
            if capture is not None:capture(label,c,raw)
            approved=base/"approved.json";metadata=base/"metadata.json"
            approved.write_bytes(c);metadata.write_bytes(raw)
            cli=subprocess.run([sys.executable,"-S","-B","-m","packreceipt","uv-runtime-review",str(approved),str(metadata),"--require-contract-sha256",hashlib.sha256(c).hexdigest()],cwd=Path(__file__).resolve().parents[1],capture_output=True,timeout=30)
            assert cli.returncode==int(not r["matches"]) and json.loads(cli.stdout)==r and approved.read_bytes()==c and metadata.read_bytes()==raw
            cmd="import importlib.metadata as m,importlib.util,json; print(json.dumps({'owners':m.packages_distributions(),'beta_present':importlib.util.find_spec('fixture_beta') is not None},sort_keys=True))"
            observed=json.loads(subprocess.check_output([str(py),"-I","-c",cmd],cwd=root,env=env,timeout=30))
            check=subprocess.run([uv,"pip","check","--python",str(py),"--offline"],cwd=root,env=env,capture_output=True,timeout=30)
            rows.append({"state":label,"expected":names,"check_exit":check.returncode,"metadata_receipt":r,"native":observed})
        assert [r["metadata_receipt"]["matches"] for r in rows]==[True,False,False,True]
        assert [r["native"]["beta_present"] for r in rows]==[True,True,True,False]
        assert all(r["check_exit"]==0 for r in rows)
    return {"uv":subprocess.check_output([uv,"--version"],text=True).strip(),"states":rows}

if __name__=="__main__":print(json.dumps(run(),sort_keys=True,indent=2))
