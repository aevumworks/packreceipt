"""Actual local npm pack/install: direct bin may be shadowed by transitive bin."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from packreceipt.npm_bin_review import inspect
from packreceipt.npm_bin_lock_review import inspect as inspect_lock

def digest(data):return hashlib.sha256(data).hexdigest()

def replay(windows_cmd=False,lock_roster=False):
    if windows_cmd!=(os.name=="nt"):raise ValueError("selected native layout does not fit OS")
    with tempfile.TemporaryDirectory(prefix="npm-bin-fixture-") as d:
        root=Path(d).resolve()
        env=dict(os.environ,NPM_CONFIG_CACHE=str(root/"cache"),NPM_CONFIG_OFFLINE="true",
                 NPM_CONFIG_IGNORE_SCRIPTS="true",NPM_CONFIG_AUDIT="false",
                 NPM_CONFIG_FUND="false",NPM_CONFIG_UPDATE_NOTIFIER="false",
                 NPM_CONFIG_USERCONFIG=str(root/"empty.npmrc"),NPM_CONFIG_GLOBALCONFIG=str(root/"global.npmrc"))
        def run(args,cwd):
            if windows_cmd and args[0]=="npm":args=["cmd.exe","/d","/c",*args]
            p=subprocess.run(args,cwd=cwd,env=env,capture_output=True,text=True,timeout=45)
            if p.returncode:raise ValueError("fixture process failed")
            return p.stdout.strip()
        def package(name,marker=None,dep=None):
            folder=root/name;folder.mkdir()
            data=dict(name=name,version="1.0.0")
            if marker:
                data["bin"]={"check-bin":"cli.js"}
                (folder/"cli.js").write_bytes(("#!/usr/bin/env node\nconsole.log("+json.dumps(marker)+")\n").encode())
            if dep:data["dependencies"]=dep
            (folder/"package.json").write_text(json.dumps(data),encoding="utf-8")
            output=run(["npm","pack","--offline","--ignore-scripts","--json"],folder)
            return folder/json.loads(output)[0]["filename"]
        old=package("b-old","TRANSITIVE")
        wrapper=package("wrapper",dep={"b-old":"file:"+old.as_posix()})
        rows=[]
        for direct in ("a-direct","z-direct"):
            tar=package(direct,"DIRECT");app=root/("app-"+direct);app.mkdir()
            (app/"package.json").write_text(json.dumps(dict(name="app",version="1.0.0",private=True,
                dependencies={direct:"file:"+tar.as_posix(),"wrapper":"file:"+wrapper.as_posix()})),encoding="utf-8")
            if lock_roster:
                run(["npm","install","--package-lock-only","--offline","--ignore-scripts","--no-audit","--no-fund"],app)
                if (app/"node_modules").exists():raise ValueError("lock-only unexpectedly installed files")
                plan=(app/"package-lock.json").read_bytes()
                roster=inspect_lock(plan)
                if roster["collision_count"]!=1:raise ValueError("preinstall collision missing")
                expected=[("b-old",[]),(direct,["dependencies"])]
                candidates=[(r["slot"],r["root_dependency_kinds"]) for r in roster["collisions"][0]["candidates"]]
                if sorted(candidates)!=sorted(expected):raise ValueError("preinstall candidate identities")
                control=inspect_lock(plan)
                if control!=roster or (app/"package-lock.json").read_bytes()!=plan:raise ValueError("lock receipt modified")
            run(["npm","install","--offline","--ignore-scripts","--no-audit","--no-fund"],app)
            approved=(root/direct/"cli.js").read_bytes()
            contract=dict(package=direct,bin="check-bin",path="cli.js",sha256=digest(approved))
            link=app/("node_modules/.bin/check-bin.cmd" if windows_cmd else "node_modules/.bin/check-bin");before=link.read_bytes() if windows_cmd else os.readlink(link)
            result=inspect(app,contract,windows_cmd=windows_cmd)
            # Only execute the two authored diagnostic scripts in this fixture.
            observed=run(["cmd.exe","/d","/c",r"node_modules\.bin\check-bin.cmd"] if windows_cmd else [str(link)],app)
            direct_output=run(["node",str(app/"node_modules"/direct/"cli.js")],app)
            if result["matched"]!=(observed=="DIRECT") or direct_output!="DIRECT" or (link.read_bytes() if windows_cmd else os.readlink(link))!=before:
                raise ValueError("receipt/physical invocation mismatch")
            row={"direct":direct,"installed":True,"actual":observed,"explicit_direct":direct_output,"receipt":result}
            if lock_roster:row["preinstall_roster"]=roster
            rows.append(row)
        return {"npm":run(["npm","--version"],root),"cases":rows}

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--windows-cmd",action="store_true");p.add_argument("--lock-roster",action="store_true");a=p.parse_args()
    print(json.dumps(replay(a.windows_cmd,a.lock_roster),sort_keys=True,indent=2))
