import copy
import unittest
from examples.onnx_cache_route_review import review, unique_pairs

APPROVED = {"schema":"packreceipt.onnx-cache-route.v1","graph_sha256":"0"*64,
            "routes":[{"input":"i0","previous_output":"o0"},{"input":"i1","previous_output":"o1"}]}

class RouteTests(unittest.TestCase):
    def test_order_not_semantic(self):
        x = copy.deepcopy(APPROVED)
        x["routes"].reverse()
        self.assertTrue(review(APPROVED,x)["matched"])

    def test_duplicate_wrong_and_missing(self):
        x = copy.deepcopy(APPROVED)
        x["routes"][1]["previous_output"] = "o0"
        result = review(APPROVED,x)
        self.assertFalse(result["matched"])
        self.assertEqual(result["duplicate_sources"],["o0"])
        with self.assertRaises(ValueError):
            review(x,APPROVED)
        x["routes"].pop()
        self.assertFalse(review(APPROVED,x)["matched"])

    def test_wrong_pin_or_ambiguous_destination(self):
        x = copy.deepcopy(APPROVED)
        x["graph_sha256"]="1"*64
        with self.assertRaises(ValueError):
            review(APPROVED,x)
        x["graph_sha256"]=APPROVED["graph_sha256"]
        x["routes"][1]["input"]="i0"
        with self.assertRaises(ValueError):
            review(APPROVED,x)
        with self.assertRaises(ValueError):
            unique_pairs([("x",1),("x",2)])
