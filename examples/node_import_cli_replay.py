"""Verify packaged native Node receipt in source, zipapp and installed wheel."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from packreceipt import __version__

ROOT=Path(__file__).resolve().parents[1]
def digest(raw): return hashlib.sha256(raw).hexdigest()
def main():
    with tempfile.TemporaryDirectory(prefix="pack-node-cli-") as tmp:
        base=Path(tmp)
        app=base/"中文 workspace";app.mkdir()
        (app/"src").mkdir();(app/"src"/"caller.mjs").write_text("",encoding="utf-8")
        dep=app/"node_modules"/"fixture-dep";dep.mkdir(parents=True)
        code=b"throw new Error('never execute selected module');\n"
        (dep/"package.json").write_text('{"name":"fixture-dep","exports":{"import":"./esm.mjs","require":"./cjs.cjs"}}',encoding="utf-8")
        (dep/"esm.mjs").write_bytes(code);(dep/"cjs.cjs").write_bytes(code)
        approved={"caller":"src/caller.mjs","specifier":"fixture-dep","mode":"import","target":"node_modules/fixture-dep/esm.mjs","sha256":digest(code)}
        contract=base/"approved.json"
        raw=json.dumps(approved,sort_keys=True).encode();contract.write_bytes(raw)
        dist=base/"dist";wheels=base/"wheels";wheels.mkdir()
        for script,out in (("build_release.py",dist),("build_wheel.py",wheels)):
            subprocess.run([sys.executable,str(ROOT/"scripts"/script),"--out-dir",str(out)],cwd=ROOT,check=True,capture_output=True,timeout=120)
        wheel,=wheels.glob("*.whl")
        target=base/"installed"
        subprocess.run([sys.executable,"-m","pip","install","--no-index","--no-deps","--target",str(target),str(wheel)],cwd=base,check=True,capture_output=True,timeout=120)
        prefixes=[([sys.executable,"-S","-B","-m","packreceipt"],ROOT),
                  ([sys.executable,"-I",str(dist/f"packreceipt-{__version__}.pyz")],base),
                  ([sys.executable,"-I","-B","-c","import sys;sys.path.insert(0,sys.argv.pop(1));from packreceipt.__main__ import main;raise SystemExit(main())",str(target)],base)]
        output={}
        # A deliberately failing Node preload must not be inherited by the wrapper.
        preload=base/"preload.cjs";preload.write_text("throw new Error('unexpected inherited preload')",encoding="utf-8")
        env=dict(os.environ)|{"NODE_OPTIONS":f'--require="{preload}"',"PYTHONIOENCODING":"utf-8"}
        def run(name,expected,pin):
            results=[]
            for prefix,cwd in prefixes:
                p=subprocess.run(prefix+["node-import-review",str(app),str(contract),"--require-contract-sha256",pin],cwd=cwd,env=env,capture_output=True,timeout=30)
                assert p.returncode==expected,(name,p.returncode,p.stderr.decode(errors="replace"))
                results.append(json.loads(p.stdout) if expected!=2 else None)
            assert results[0]==results[1]==results[2]
            output[name]={"exit":expected,"reason":results[0]["reason"] if results[0] else "invalid"}
        run("exact",0,digest(raw))
        run("wrong_pin",2,"0"*64)
        duplicate=raw.replace(b'"caller":',b'"caller":"src/caller.mjs","caller":',1);contract.write_bytes(duplicate)
        run("duplicate_contract_key",2,digest(duplicate))
        contract.write_bytes(raw)
        changed=code+b"// changed\n";(dep/"esm.mjs").write_bytes(changed)
        run("changed_bytes",1,digest(raw))
        (dep/"esm.mjs").write_bytes(code)
        outside=base/"node_modules"/"fixture-dep";outside.parent.mkdir();dep.rename(outside)
        run("same_bytes_ancestor",1,digest(raw))
        outside.rename(dep);(dep/"esm.mjs").unlink()
        run("missing_export",1,digest(raw))
        assert contract.read_bytes()==raw
        print(json.dumps(output,sort_keys=True))
if __name__=="__main__":main()
