import copy
import unittest
from examples.onnx_interface_review import review
class InterfaceTests(unittest.TestCase):
    def test_symbol_relation_vs_label(self):
        x={"inputs":[{"name":"x","dtype":"FLOAT","shape":[{"symbol":"N"},2],"initializer_default":False}],"outputs":[{"name":"y","dtype":"FLOAT","shape":[{"symbol":"N"},2]}]}
        c={"schema":"packreceipt.onnx-interface.v1","symbol_policy":"relation","interface":x}
        renamed=copy.deepcopy(x)
        for k in ["inputs","outputs"]:renamed[k][0]["shape"][0]["symbol"]="other"
        self.assertTrue(review(c,renamed)["matches"])
        self.assertFalse(review({**c,"symbol_policy":"exact"},renamed)["matches"])
        renamed["outputs"][0]["shape"][0]["symbol"]="independent"
        self.assertFalse(review(c,renamed)["matches"])
    def test_unknown_rank_scalar_and_default_not_equivalent(self):
        x={"inputs":[{"name":"x","dtype":"FLOAT","shape":[],"initializer_default":False}],"outputs":[]}
        c={"schema":"packreceipt.onnx-interface.v1","symbol_policy":"exact","interface":x}
        y=copy.deepcopy(x);y["inputs"][0]["shape"]=None
        self.assertFalse(review(c,y)["matches"])
        y=copy.deepcopy(x);y["inputs"][0]["initializer_default"]=True
        self.assertFalse(review(c,y)["matches"])
        y=copy.deepcopy(x);y["inputs"].append(y["inputs"][0])
        with self.assertRaises(ValueError):review(c,y)
