import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
class ActionVerifyTests(unittest.TestCase):
    def test_action_wrapper_results_and_paths(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);folder=p/"folder ; data";folder.mkdir();(folder/"file.txt").write_text("approved")
            reports=p/"reports";reports.mkdir();manifest=p/"approved.json"
            subprocess.run([sys.executable,"-S","-B","-m","packreceipt","scan",str(folder),"--out",str(manifest)],cwd=ROOT,check=True,capture_output=True)
            pin=hashlib.sha256(manifest.read_bytes()).hexdigest()
            base={"GITHUB_WORKSPACE":str(p),"PACK_FOLDER":folder.name,"PACK_MANIFEST":manifest.name,"PACK_MANIFEST_PIN":pin}
            def run(name,changes=None):
                import os
                env={**os.environ,**base,"PACK_HTML":f"reports/{name}.html","PACK_JSON":f"reports/{name}.json",
                       "GITHUB_OUTPUT":str(p/(name+".output")),**(changes or {})}
                q=subprocess.run([sys.executable,"-I","-S","-B",str(ROOT/"scripts/action_verify.py")],env=env,capture_output=True)
                return q.returncode,(p/(name+".output")).read_text()
            self.assertEqual(run("exact"),(0,"exit-code=0\nverdict=matched\n"))
            self.assertTrue(json.loads((reports/"exact.json").read_text())["matches"])
            (folder/"file.txt").write_text("different")
            self.assertEqual(run("changed"),(1,"exit-code=1\nverdict=differs\n"))
            self.assertFalse(json.loads((reports/"changed.json").read_text())["matches"])
            self.assertEqual(run("pin",{"PACK_MANIFEST_PIN":"0"*64}),(2,"exit-code=2\nverdict=unavailable\n"))
            self.assertFalse((reports/"pin.json").exists())
            self.assertEqual(run("escape",{"PACK_HTML":"../escape.html"})[0],2)
            self.assertEqual(run("inside",{"PACK_HTML":folder.name+"/report.html"})[0],2)
            self.assertEqual(run("overwrite",{"PACK_HTML":manifest.name})[0],2)
            self.assertEqual(hashlib.sha256(manifest.read_bytes()).hexdigest(),pin)
