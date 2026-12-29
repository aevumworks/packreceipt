import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from packreceipt.npm_bin_lock_review import inspect
def raw(packages):return json.dumps(dict(lockfileVersion=3,packages=packages)).encode()
BASE={"":{"dependencies":{"a":"1"}},"node_modules/a":{"bin":{"tool":"cli.js"}}}
class LockBinTests(unittest.TestCase):
    def test_declared_collision_and_nested_control(self):
        data={**BASE,"node_modules/b":{"bin":{"tool":"cli.js"}}}
        r=inspect(raw(data));self.assertEqual(r["collision_count"],1);self.assertFalse(r["winner_predicted"])
        self.assertEqual([i["root_dependency_kinds"] for i in r["collisions"][0]["candidates"]],[["dependencies"],[]])
        self.assertEqual(inspect(raw({**BASE,"node_modules/a/node_modules/b":{"bin":{"tool":"cli.js"}}}))["collision_count"],0)
        r=inspect(raw({**BASE,"node_modules/b":{"bin":{"Tool":"cli.js"}}}))
        self.assertEqual(r["collision_count"],1);self.assertFalse(r["collisions"][0]["exact_name_collision"])
    def test_fail_closed_workspace_and_nonexplicit(self):
        for data in ({**BASE,"node_modules/b":{"link":True}},{**BASE,"node_modules/b":{"bin":"cli.js"}},
                     {**BASE,"node_modules/b":{"bin":{"tool":"../cli.js"}}},
                     {**BASE,"packages/workspace":{}}):
            with self.assertRaises(ValueError):inspect(raw(data))
    def test_cli_exit_and_unchanged(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"package-lock.json"
            for data,expected in ((BASE,0),({**BASE,"node_modules/b":{"bin":{"tool":"cli.js"}}},1)):
                selected=raw(data);p.write_bytes(selected)
                cmd=[sys.executable,"-B","-m","packreceipt","npm-bin-lock-review",str(p),"--require-lock-sha256",hashlib.sha256(selected).hexdigest()]
                r=subprocess.run(cmd,capture_output=True);self.assertEqual(r.returncode,expected,r.stderr)
                self.assertEqual(p.read_bytes(),selected)
                self.assertEqual(subprocess.run(cmd[:-1]+["0"*64],capture_output=True).returncode,2)
if __name__=="__main__":unittest.main()
