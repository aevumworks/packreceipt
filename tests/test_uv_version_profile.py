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
