import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from examples.npm_export_review import ABSENT, choose, export_map, inspect

PKG="packreceipt-fictional-fixture"
FILES={name:(("module.exports=" if name.endswith(".cjs") else "export default ")+json.dumps(name)+";\n").encode()
       for name in ("esm.mjs","cjs.cjs","feature.mjs","alternate.mjs")}
TARGETS=[(".","import","esm.mjs"),(".","require","cjs.cjs"),("./feature","import","feature.mjs")]
CONTRACT={"package":PKG,"targets":[{"subpath":s,"mode":m,"path":f,"sha256":hashlib.sha256(FILES[f]).hexdigest()}
                                  for s,m,f in TARGETS]}


class NPMExportTests(unittest.TestCase):
    def test_explicit_condition_order_and_refusals(self):
        self.assertEqual(choose({"default":"./a.js","require":"./b.js"},"require"),"a.js")
        self.assertEqual(choose({"types":"./index.d.ts","import":"./a.js","require":"./b.js"},"require"),"b.js")
        self.assertEqual(choose({"node":{"import":"./a.js"},"require":"./b.js"},"require"),"b.js")
        self.assertIsNone(choose({"node":None,"require":"./b.js"},"require"))
        self.assertIs(choose({"import":"./a.js"},"require"),ABSENT)
        for bad in ({"./*":"./a.js"},{"node":["./a.js"]},{"browser":"./a.js"},"./../a.js",
                    "./node_modules/x.js","./a%20b.js",{"./a":"./a.js","node":"./b.js"}):
            with self.subTest(bad=bad),self.assertRaises(ValueError):
                export_map(bad)

    def test_native_pack_install_and_conditional_exports(self):
        # This native test only executes code authored in FILES above. No third-party scripts.
        if sys.platform != "linux":
            self.skipTest("native npm replay is scoped to Linux")
        node=shutil.which("node");npm=shutil.which("npm")
        if not node or not npm or not subprocess.check_output([node,"--version"],text=True).startswith("v24."):
            self.skipTest("Node 24 and npm required")
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            config=root/"npmrc";config.write_text("")
            env=os.environ.copy();env["npm_config_userconfig"]=str(config)
            base=[npm,"--cache",str(root/"cache"),"--offline","--ignore-scripts"]
            expected={"good":[(0,"esm.mjs"),(0,"cjs.cjs"),(0,"feature.mjs")],
                      "missing_require":[(0,"esm.mjs"),(1,None),(0,"feature.mjs")],
                      "default_first":[(0,"esm.mjs"),(0,"esm.mjs"),(0,"feature.mjs")],
                      "wrong_feature":[(0,"esm.mjs"),(0,"cjs.cjs"),(0,"alternate.mjs")]}
            contract=root/"contract.json";contract.write_text(json.dumps(CONTRACT),encoding="utf8")
            for case,answers in expected.items():
                folder=root/case;folder.mkdir()
                for name,data in FILES.items():
                    (folder/name).write_bytes(data)
                files=list(FILES)
                (folder/"index.d.ts").write_text("declare const value: string; export default value;")
                files.append("index.d.ts")
                exports={".":{"types":"./index.d.ts","import":"./esm.mjs","require":"./cjs.cjs","default":"./esm.mjs"},
                         "./feature":"./feature.mjs"}
                if case=="missing_require":
                    files.remove("cjs.cjs")
                if case=="default_first":
                    exports["."]={"default":"./esm.mjs","import":"./esm.mjs","require":"./cjs.cjs"}
                if case=="wrong_feature":
                    exports["./feature"]="./alternate.mjs"
                (folder/"package.json").write_text(json.dumps({"name":PKG,"version":"1.0.0","files":files,
                                                               "exports":exports}),encoding="utf8")
                packed=subprocess.run(base+["pack","--json"],cwd=folder,env=env,check=True,capture_output=True,timeout=60)
                tarball=folder/json.loads(packed.stdout)[0]["filename"];original=tarball.read_bytes()
                consumer=root/(case+"-consumer");consumer.mkdir()
                subprocess.run(base+["install","--no-audit","--no-fund","--no-package-lock",str(tarball)],
                               cwd=consumer,env=env,check=True,capture_output=True,timeout=60)
                result=inspect(tarball,CONTRACT)
                self.assertEqual(result["matched"],case=="good")
                for (sub,mode,target),actual_expected,row in zip(TARGETS,answers,result["targets"]):
                    spec=PKG if sub=="." else PKG+sub[1:]
                    if mode=="import":
                        js=f"import value from {json.dumps(spec)}; console.log(JSON.stringify(value))"
                    else:
                        js=f"const v=require({json.dumps(spec)}); console.log(JSON.stringify(typeof v==='string'?v:v.default))"
                    r=subprocess.run([node,"--input-type="+("module" if mode=="import" else "commonjs"),"-e",js],
                                     cwd=consumer,check=False,capture_output=True,timeout=30,text=True)
                    expected_code,selected=actual_expected
                    self.assertEqual(r.returncode,expected_code,r.stderr)
                    if selected is not None:
                        self.assertEqual(json.loads(r.stdout),selected)
                        self.assertEqual(row["selected_path"],selected)
                        self.assertTrue(row["present"])
                        self.assertEqual(row["matched"],selected==target)
                    else:
                        self.assertIn("MODULE_NOT_FOUND",r.stderr)
                        self.assertFalse(row["present"])
                        self.assertFalse(row["matched"])
                cli=subprocess.run([sys.executable,"-B","-m","packreceipt","npm-export-review",str(tarball),str(contract)],
                                   capture_output=True,timeout=30)
                self.assertEqual(cli.returncode,int(case!="good"),cli.stderr)
                self.assertEqual(json.loads(cli.stdout),{**result,"contract_sha256":hashlib.sha256(contract.read_bytes()).hexdigest()})
                self.assertEqual(original,tarball.read_bytes())
            print("npm pack/install succeeded for all four original tarballs; 12 native Node loads, three wrong/missing export targets detected")
