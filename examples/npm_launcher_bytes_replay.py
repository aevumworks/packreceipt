"""Actual offline npm pack/install of authored print-only Node launchers."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import tarfile

from packreceipt.npm_bin_review import inspect


def digest(data):
    return hashlib.sha256(data).hexdigest()


def replay():
    if os.name != "posix":
        raise ValueError("native POSIX fixture required")
    rows=[]
    with tempfile.TemporaryDirectory(prefix="npm-launcher-") as t:
        root=Path(t).resolve()
        env=dict(os.environ,NPM_CONFIG_CACHE=str(root/"cache"),NPM_CONFIG_OFFLINE="true",
                 NPM_CONFIG_IGNORE_SCRIPTS="true",NPM_CONFIG_AUDIT="false",NPM_CONFIG_FUND="false",
                 NPM_CONFIG_UPDATE_NOTIFIER="false",NPM_CONFIG_USERCONFIG=str(root/"empty.npmrc"),
                 NPM_CONFIG_GLOBALCONFIG=str(root/"global.npmrc"))
        def run(args,cwd):
            p=subprocess.run(args,cwd=cwd,env=env,capture_output=True,timeout=45)
            if p.returncode:raise RuntimeError("authored package operation failed")
            return p.stdout
        for label,bom,eol in (("lf",b"",b"\n"),("crlf",b"",b"\r\n"),("bom",b"\xef\xbb\xbf",b"\n"),
                              ("bom-crlf",b"\xef\xbb\xbf",b"\r\n")):
            src=root/label;src.mkdir()
            name="fixture-"+label
            raw=bom+b"#!/usr/bin/env node"+eol+b'console.log("FIXTURE")'+eol
            (src/"cli.js").write_bytes(raw)
            (src/"package.json").write_text(json.dumps({"name":name,"version":"1.0.0","bin":{"marker":"cli.js"}}),encoding="utf8")
            archive=src/json.loads(run(["npm","pack","--offline","--ignore-scripts","--json"],src))[0]["filename"]
            with tarfile.open(archive) as tf:
                packed=tf.extractfile("package/cli.js").read()
            if packed!=raw:raise RuntimeError("unexpected packed content")
            app=root/("app-"+label);app.mkdir()
            (app/"package.json").write_text(json.dumps({"name":"app","version":"1.0.0","private":True,
                "dependencies":{name:"file:"+archive.as_posix()}}),encoding="utf8")
            run(["npm","install","--offline","--ignore-scripts","--no-audit","--no-fund"],app)
            installed=app/"node_modules"/name/"cli.js";data=installed.read_bytes()
            # Independent expected install variants: original or exactly
            # first-line CRLF->LF, never learn the pin from installed bytes.
            normalized=raw.replace(b"#!/usr/bin/env node\r\n",b"#!/usr/bin/env node\n",1)
            contract={"package":name,"bin":"marker","path":"cli.js","sha256":digest(raw)}
            original=inspect(app,contract)
            normalized_result=inspect(app,{**contract,"sha256":digest(normalized)})
            if original["matched"]!=(data==raw) or normalized_result["matched"]!=(data==normalized):
                raise RuntimeError("receipt identity mismatch")
            # No package code executed: inspect only actual npm-generated local link.
            rows.append({"case":label,"source_equals_tarball":packed==raw,
                         "source_equals_installed":data==raw,"normalized_equals_installed":data==normalized,
                         "original_receipt":original,"normalized_receipt":normalized_result,
                         "source_unchanged":(src/"cli.js").read_bytes()==raw})
        return {"npm":run(["npm","--version"],root).decode().strip(),"cases":rows,"installed_code_executed":False}


if __name__=="__main__":print(json.dumps(replay(),sort_keys=True,indent=2))
