"""Run actual npm-bundled cmd-shim generator on POSIX; never execute .cmd."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
from packreceipt.npm_bin_review import cmd_target,inspect

def replay():
    npm=Path(shutil.which("npm")).resolve()
    module=npm.parents[1]/"node_modules/cmd-shim"
    version=json.loads((module/"package.json").read_text())["version"]
    if version!="8.0.0":raise ValueError("expected pinned cmd-shim 8.0.0")
    with tempfile.TemporaryDirectory(prefix="packreceipt-cmd-template-") as d:
        root=Path(d);bin_dir=root/"node_modules/.bin";bin_dir.mkdir(parents=True)
        src=b'#!/usr/bin/env node\nconsole.log("DIRECT")\n'
        for name in ("own","other"):
            p=root/"node_modules"/name;p.mkdir()
            (p/"cli.js").write_bytes(src)
            (p/"package.json").write_text('{"bin":{"cli":"cli.js"}}')
        (root/"package.json").write_text('{"dependencies":{"own":"1"}}')
        contract=dict(package="own",bin="cli",path="cli.js",sha256=hashlib.sha256(src).hexdigest())
        rows=[]
        for name in ("own","other"):
            proc=subprocess.run(["node","-e","require(process.argv[1])(process.argv[2],process.argv[3]).catch(e=>{console.error(e);process.exitCode=1})",str(module),str(root/"node_modules"/name/"cli.js"),str(bin_dir/"cli")],capture_output=True,timeout=30)
            if proc.returncode:raise ValueError("cmd-shim generator failed")
            result=inspect(root,contract,windows_cmd=True)
            if result["matched"]!=(name=="own"):raise ValueError("template receipt mismatch")
            rows.append({"target":name,"receipt":result})
        data=(bin_dir/"cli.cmd").read_bytes()
        for invalid in (data+b"REM additional line\r\n",data.replace(b"SETLOCAL",b"REM SETLOCAL"),data.replace(b"other",b"..")):
            try:cmd_target(invalid)
            except ValueError:pass
            else:raise ValueError("modified template accepted")
        return {"cmd_shim":version,"native_generated":rows,"tampered_templates_refused":3,"windows_cmd_executed":False}
if __name__=="__main__":print(json.dumps(replay(),indent=2,sort_keys=True))
