"""Calibrate an explicitly selected browser-import binding using real esbuild."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest
import io

from packreceipt.npm_export_review import inspect, choose, export_map

PKG = "packreceipt-browser-fixture"
FILES = {name: f"export default {json.dumps(name)};\n".encode()
         for name in ("client.mjs", "server.mjs")}
CONTRACT = {"package": PKG, "targets": [
    {"subpath": ".", "mode": mode, "path": name, "sha256": hashlib.sha256(FILES[name]).hexdigest()}
    for mode,name in (("import","server.mjs"),("browser-import","client.mjs"))]}


def manifest(case):
    exports = {"browser":"./client.mjs","node":"./server.mjs","default":"./server.mjs"}
    if case == "default-first":
        exports = {"default":"./server.mjs", "browser":"./client.mjs","node":"./server.mjs"}
    return {"name":PKG,"version":"1.0.0","exports":exports}


class BrowserExportTests(unittest.TestCase):
    def test_browser_is_explicit_and_legacy_mapping_refused(self):
        m = manifest("correct")["exports"]
        with self.assertRaises(ValueError):
            export_map(m)
        self.assertEqual(choose(export_map(m,browser=True)["."],"browser-import"),"client.mjs")
        self.assertEqual(choose(m,"import"),"server.mjs")
        with tempfile.TemporaryDirectory() as tmp:
            archive=Path(tmp)/"x.tgz"
            data=manifest("correct")
            data["browser"]={"./client.mjs":"./server.mjs"}
            with tarfile.open(archive,"w:gz") as f:
                for name,value in {"package.json":json.dumps(data).encode(),**FILES}.items():
                    info=tarfile.TarInfo("package/"+name);info.size=len(value);f.addfile(info,io.BytesIO(value))
            with self.assertRaises(ValueError):
                inspect(archive,CONTRACT)

    def test_native_esbuild_with_node_control(self):
        node=shutil.which("node");npm=shutil.which("npm")
        esbuild=os.environ.get("PACKRECEIPT_ESBUILD_MODULE")
        if sys.platform!="linux" or not node or not npm or not esbuild:
            self.skipTest("requires Linux, Node/npm, and pinned esbuild module path")
        esbuild=str(Path(esbuild).resolve())
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); config=root/"npmrc";config.write_text("")
            env={**os.environ,"npm_config_userconfig":str(config)}
            commands=[npm,"--cache",str(root/"cache"),"--offline","--ignore-scripts"]
            contract=root/"contract.json";contract.write_text(json.dumps(CONTRACT),encoding="utf8")
            for case,browser_target in (("correct","client.mjs"),("default-first","server.mjs"),
                                        ("missing-browser",None)):
                folder=root/case;folder.mkdir()
                package=manifest(case)
                package["files"]=[name for name in FILES if case!="missing-browser" or name!="client.mjs"]
                for name,content in FILES.items():
                    (folder/name).write_bytes(content)
                (folder/"package.json").write_text(json.dumps(package),encoding="utf8")
                p=subprocess.run(commands+["pack","--json"],cwd=folder,env=env,check=True,capture_output=True,timeout=30)
                archive=folder/json.loads(p.stdout)[0]["filename"]
                consumer=root/(case+"-consumer");consumer.mkdir()
                subprocess.run(commands+["install","--no-audit","--no-fund","--no-package-lock",str(archive)],
                               cwd=consumer,env=env,check=True,capture_output=True,timeout=30)
                n=subprocess.run([node,"--input-type=module","-e",
                    f"import v from {json.dumps(PKG)}; console.log(JSON.stringify(v))"],
                    cwd=consumer,check=True,capture_output=True,text=True,timeout=30)
                self.assertEqual(json.loads(n.stdout),"server.mjs")
                js=f"""
const esbuild=require({json.dumps(esbuild)});
if(esbuild.version!=='0.25.12') throw Error('unexpected esbuild version');
(async()=>{{
 try {{
   const r=await esbuild.build({{stdin:{{contents:'import v from "{PKG}"; console.log(v)',resolveDir:process.cwd()}},
    bundle:true, platform:'browser', conditions:[], mainFields:[], resolveExtensions:[],
    write:false, metafile:true, logLevel:'silent'}});
   console.log(JSON.stringify(Object.keys(r.metafile.inputs).filter(x=>x.startsWith('node_modules/{PKG}/')).map(x=>x.split('/').pop())));
 }} catch(e) {{
   if(!e.errors || !e.errors.some(x=>x.text.includes('Could not resolve'))) throw e;
   console.log('null');
 }}
}})().catch(e=>{{console.error(e);process.exitCode=2;}});
"""
                p=subprocess.run([node,"-e",js],cwd=consumer,check=True,capture_output=True,text=True,timeout=30)
                native=json.loads(p.stdout)
                self.assertEqual(native,[browser_target] if browser_target else None)
                receipt=inspect(archive,CONTRACT)
                self.assertTrue(receipt["targets"][0]["matched"])
                self.assertEqual(receipt["targets"][1]["present"],browser_target is not None)
                if browser_target:
                    self.assertEqual(receipt["targets"][1]["selected_path"],browser_target)
                self.assertEqual(receipt["matched"],case=="correct")
                cli=subprocess.run([sys.executable,"-B","-m","packreceipt","npm-export-review",
                    str(archive),str(contract)],capture_output=True,timeout=30)
                self.assertEqual(cli.returncode,int(case!="correct"),cli.stderr)
                self.assertEqual(json.loads(cli.stdout),{**receipt,"contract_sha256":hashlib.sha256(contract.read_bytes()).hexdigest()})
