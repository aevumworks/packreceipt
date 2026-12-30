import unittest
from packreceipt.tokenizer_roundtrip import compare_ids
class TestRoundtrip(unittest.TestCase):
    def test_compare(self):
        self.assertTrue(compare_ids([[1,2],[]],[[1,2],[]])["matches"])
        self.assertEqual(compare_ids([[1,2],[3]],[[2,1],[3]])["different_probes"],[0])
    def test_reject(self):
        for a,b in (([[True]],[[1]]),([[-1]],[[0]]),([[2**32]],[[0]]),([[1]],[[1],[2]])):
            with self.assertRaises(ValueError):compare_ids(a,b)

    def test_pinned_capture(self):
        from pathlib import Path
        from packreceipt.tokenizer_roundtrip import review_path
        root=Path(__file__).resolve().parents[1]/"examples"
        for v,pin,n in (("0.23.2","fec286aadd21ffcaf0e132d3e8b9e54f108b74763f62b451209facf362f39689",8),("1.0.1","defa35ac3222261c05320b8f5f351f3cb24b7235eb64f3bbf3460cbe20240c2d",0)):
            p=root/f"tokenizer-roundtrip-{v}-plan.json";c=root/f"tokenizer-roundtrip-{v}-capture.json"
            self.assertEqual(review_path(p,c,pin)["different_probes"],n)
            with self.assertRaises(ValueError):review_path(p,c,"0"*64)
