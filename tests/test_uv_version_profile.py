import unittest
from packreceipt.uv_version_profile import assess_suffix
class SuffixProfileTest(unittest.TestCase):
    def test_boundary(self):
        for kind in (".dev",".post","a","b","rc"):
            for suffix,expected in (("0",False),("18446744073709551613",False),
                                    ("18446744073709551614",False),("18446744073709551615",True),
                                    ("2026122715251800000402",True)):
                with self.subTest(kind=kind,suffix=suffix):
                    self.assertEqual(assess_suffix("0.1"+kind+suffix)["outside_observed_uv_suffix_limit"],expected)
    def test_unsupported(self):
        for v in (None,"0.1","0.1.dev01","000.1.dev1","0.1.dev","0.1+local","1!0.1.dev1","123456789.1.dev1","0.1.dev"+"1"*300):
            with self.subTest(v=v),self.assertRaises(ValueError):assess_suffix(v)

    def test_named_roster(self):
        import hashlib
        import json
        from pathlib import Path
        import tempfile
        from packreceipt.uv_version_profile import review_path
        root=Path(__file__).resolve().parents[1]
        fixture=root/"examples"/"uv-version-suffix-approved.json"
        self.assertEqual(hashlib.sha256(fixture.read_bytes()).hexdigest(),"0a0cb2aa5311779eb1f6f5746182394fd7b87705d6e0b52bd9a981c4aa61d705")
        result=review_path(fixture,"0a0cb2aa5311779eb1f6f5746182394fd7b87705d6e0b52bd9a981c4aa61d705")
        self.assertEqual(result["outside_limit"],["fixture-outside"])
        with self.assertRaises(ValueError):review_path(fixture,"0"*64)
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"bad.json"
            for raw in (b'{"schema":"uv-suffix-plan-v1","distributions":{"fixture":"0.1.dev0","fixture":"0.1.dev1"}}',
                        json.dumps({"schema":"uv-suffix-plan-v1","distributions":{"Fixture":"0.1.dev1"}}).encode(),
                        json.dumps({"schema":"uv-suffix-plan-v1","distributions":{"fixture":"0.1"}}).encode()):
                p.write_bytes(raw)
                with self.assertRaises(ValueError):review_path(p,hashlib.sha256(raw).hexdigest())
