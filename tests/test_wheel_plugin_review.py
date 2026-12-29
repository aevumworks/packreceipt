import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from examples.wheel_tag_replay import write_variant
from packreceipt.wheel_plugin_review import review


def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()


class WheelPluginReviewTests(unittest.TestCase):
    def test_exact_group_roster_collision_and_cli(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            def wheel(name,declarations):
                path=root/f"{name}-1.0-py3-none-any.whl"
                info=f"{name}-1.0.dist-info";rec=info+"/RECORD"
                write_variant(path,{rec:b"",info+"/entry_points.txt":declarations,f"{name}/__init__.py":b"# fixture"},rec)
                return path
            a=wheel("alpha",b"[fixture.plugins]\nlookup=alpha:run\n")
            b=wheel("beta",b"[fixture.plugins]\nlookup=beta:run\n")
            module=wheel("module",b"[fixture.plugins]\nlookup=module.plugin\n")
            other=wheel("other",b"[other.plugins]\nlookup=other:run\n")
            def approved(paths,name="lookup",target="alpha:run"):
                plan={"group":"fixture.plugins","wheels":{p.name:digest(p) for p in paths},
                      "entries":{name:{"wheel":a.name,"target":target}}}
                raw=json.dumps(plan).encode()
                return raw,hashlib.sha256(raw).hexdigest()
            cases=[
                ([a,other],"lookup","alpha:run","matched"),
                ([a,b],"lookup","alpha:run","ambiguous"),
                ([b,a],"lookup","alpha:run","ambiguous"),
                ([a],"lookup","alpha:other","binding_changed"),
                ([a],"Lookup","alpha:run","missing"),
            ]
            raw_module=json.dumps({"group":"fixture.plugins","wheels":{module.name:digest(module)},
                "entries":{"lookup":{"wheel":module.name,"target":"module.plugin"}}}).encode()
            module_pin=hashlib.sha256(raw_module).hexdigest()
            self.assertTrue(review([module],raw_module,module_pin)["matched"])
            module_contract=root/"module-contract.json";module_contract.write_bytes(raw_module)
            module_cli=subprocess.run([sys.executable,"-S","-B","-m","packreceipt",
                "wheel-plugin-review",str(module_contract),str(module),"--require-contract-sha256",module_pin],
                capture_output=True,text=True,timeout=20)
            self.assertEqual(module_cli.returncode,0,module_cli.stderr)
            self.assertTrue(json.loads(module_cli.stdout)["matched"])
            p=root/"contract.json"
            for selected,name,target,status in cases:
                with self.subTest(status=status,selected=selected):
                    raw,pin=approved(selected,name,target);p.write_bytes(raw)
                    result=review(selected,raw,pin)
                    self.assertEqual(result["entries"][name]["status"],status)
                    self.assertEqual(result["matched"],status=="matched")
                    cli=subprocess.run([sys.executable,"-S","-B","-m","packreceipt",
                        "wheel-plugin-review",str(p),*map(str,selected),
                        "--require-contract-sha256",pin],capture_output=True,text=True,timeout=20)
                    self.assertEqual(cli.returncode,int(status!="matched"),cli.stderr)
                    self.assertEqual(json.loads(cli.stdout),result)
                    self.assertEqual(p.read_bytes(),raw)
            raw,pin=approved([a,other])
            with self.assertRaises(ValueError):review([a],raw,pin)
            with self.assertRaises(ValueError):review([a,other],raw,"0"*64)
            old=other.read_bytes();other.write_bytes(old+b"bad")
            with self.assertRaises(ValueError):review([a,other],raw,pin)
            self.assertEqual(other.read_bytes(),old+b"bad")
    def test_ambiguous_metadata_and_unapproved_extra(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);p=root/"fixture-1.0-py3-none-any.whl";info="fixture-1.0.dist-info";rec=info+"/RECORD"
            def check(data,expected):
                write_variant(p,{rec:b"",info+"/entry_points.txt":data},rec)
                raw=json.dumps({"group":"fixture.plugins","wheels":{p.name:digest(p)},"entries":expected}).encode()
                return review([p],raw,hashlib.sha256(raw).hexdigest())
            self.assertEqual(check(b"[fixture.plugins]\nother=fixture:run\n",{})["entries"]["other"]["status"],"unexpected")
            self.assertTrue(check(b"[other.plugins]\nlookup=fixture:run\n",{})["matched"])
            with self.assertRaises(ValueError):check(b"[fixture.plugins]\nlookup=fixture:run\nlookup=fixture:other\n",{})
            with self.assertRaises(ValueError):check(b"[fixture.plugins]\nlookup=fixture:run [extra]\n",{})

            for target in ("fixture:",":run","fixture..plugin","fixture:run:other",
                           "fixture.plugin [extra]","fixture-name","fixture.plugin()"):
                with self.subTest(target=target),self.assertRaises(ValueError):
                    check(("[fixture.plugins]\nlookup="+target+"\n").encode(),{})
