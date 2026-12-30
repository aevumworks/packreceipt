import unittest
from packreceipt.tokenizer_roundtrip import compare_ids
class TestRoundtrip(unittest.TestCase):
    def test_compare(self):
        self.assertTrue(compare_ids([[1,2],[]],[[1,2],[]])["matches"])
        self.assertEqual(compare_ids([[1,2],[3]],[[2,1],[3]])["different_probes"],[0])
    def test_reject(self):
        for a,b in (([[True]],[[1]]),([[-1]],[[0]]),([[2**32]],[[0]]),([[1]],[[1],[2]])):
            with self.assertRaises(ValueError):compare_ids(a,b)
