import hashlib,json,unittest
from packreceipt.compose_storage_review import review

def cfg(name="alpha_data",source="/demo/imports",ro=True,driver_opts=None):
    return {"services":{"archive":{"volumes":[{"type":"volume","source":"data","target":"/srv/data","volume":{}},{"type":"bind","source":source,"target":"/srv/imports","read_only":ro}]}},
            "volumes":{"data":{"name":name,"driver_opts":driver_opts or {}}}}
def compare(a,b):
    raw=json.dumps(a).encode();return review(raw,json.dumps(b).encode(),hashlib.sha256(raw).hexdigest())
class TestComposeStorage(unittest.TestCase):
    def test_exact_and_reorder(self):
        a=cfg();b=cfg();b["services"]["archive"]["volumes"].reverse()
        self.assertTrue(compare(a,b)["matches"])
    def test_independent_changes(self):
        a=cfg();b=cfg(name="beta_data",source="/new/imports",ro=False,driver_opts={"device":"/other"})
        r=compare(a,b);self.assertEqual((r["endpoint_changes"],r["read_only_changes"],r["volume_policy_changes"]),(2,1,1))
    def test_named_alias_and_subpath(self):
        a=cfg();b=cfg();b["volumes"]["alias"]=b["volumes"].pop("data");b["services"]["archive"]["volumes"][0]["source"]="alias"
        self.assertTrue(compare(a,b)["matches"])
        b["services"]["archive"]["volumes"][0]["volume"]["subpath"]="other";self.assertEqual(compare(a,b)["endpoint_changes"],1)
    def test_roster(self):
        a=cfg();b=cfg();b["services"]["archive"]["volumes"][1]["target"]="/srv/other"
        r=compare(a,b);self.assertEqual((r["missing_mounts"],r["added_mounts"]),(1,1))
    def test_invalid(self):
        a=cfg();raw=json.dumps(a).encode()
        with self.assertRaises(ValueError):review(raw,raw,"0"*64)
        b=cfg();b["services"]["archive"]["volumes"][0].pop("source")
        with self.assertRaises(ValueError):compare(a,b)
        b=cfg();b["services"]["archive"]["volumes"].append(b["services"]["archive"]["volumes"][0])
        with self.assertRaises(ValueError):compare(a,b)
