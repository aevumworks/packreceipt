import hashlib,json,unittest
from packreceipt.uv_runtime_review import review

def dump(v):return json.dumps(v).encode()
def plan():
    return dump({"schema":"uv-runtime-roster-v1","modules":{"my_module":[{"name":"Demo-Pkg","version":"1"}]}})
def snapshot():
    return {"schema":{"version":"preview"},"environment":{"packages":{"p":{"name":"demo_pkg","version":"1"}}},"resolution":{"p":{"name":"demo-pkg","version":"1"}},"modules":{"my_module":{"owners":[{"package_id":"p"}]}}}
def run(s):
    p=plan();return review(p,dump(s),hashlib.sha256(p).hexdigest())

class RuntimeOwnership(unittest.TestCase):
    def test_identity(self):
        self.assertTrue(run(snapshot())["matches"])
    def test_unmanaged_even_if_same_name_and_version(self):
        s=snapshot();s["resolution"].clear()
        r=run(s);self.assertFalse(r["matches"]);self.assertEqual(r["modules"][0]["status"],"unmanaged")
    def test_extra_unmanaged_rejected(self):
        s=snapshot();s["environment"]["packages"]["extra"]={"name":"leftover","version":"1"}
        r=run(s);self.assertFalse(r["matches"]);self.assertEqual(r["unmanaged_installed"],[["leftover","1"]])
    def test_missing_and_wrong(self):
        s=snapshot();s["modules"].clear();self.assertEqual(run(s)["modules"][0]["status"],"missing")
        s=snapshot();s["environment"]["packages"]["p"]["version"]="2";s["resolution"]["p"]["version"]="2"
        self.assertEqual(run(s)["modules"][0]["status"],"wrong_owners")
    def test_unknown_owner_and_inconsistent(self):
        s=snapshot();s["modules"]["my_module"]["owners"]=[{"package_id":"absent"}]
        with self.assertRaises(ValueError):run(s)
        s=snapshot();s["resolution"]["p"]["version"]="2"
        with self.assertRaises(ValueError):run(s)
    def test_pin_and_invalid_schema(self):
        with self.assertRaises(ValueError):review(plan(),dump(snapshot()),"0"*64)
        s=snapshot();s["schema"]={"version":"new"}
        with self.assertRaises(ValueError):run(s)
