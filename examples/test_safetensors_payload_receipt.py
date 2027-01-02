import copy,hashlib,json,unittest
from pathlib import Path
from examples.safetensors_payload_receipt import capture,review
ROOT=Path(__file__).parent/"safetensors-layout-demo"
class PayloadTests(unittest.TestCase):
    def test_same_shape_wrong_values(self):
        plan=json.loads((ROOT/"plan.json").read_text())
        good=capture((ROOT/"good.safetensors").read_bytes());wrong=capture((ROOT/"wrong.safetensors").read_bytes())
        self.assertEqual(good["weight"]["shape"],wrong["weight"]["shape"])
        self.assertEqual(good["weight"]["dtype"],wrong["weight"]["dtype"])
        self.assertTrue(review(plan,good)["accepted"]);self.assertFalse(review(plan,wrong)["accepted"])
    def test_incomplete(self):
        raw=(ROOT/"good.safetensors").read_bytes()
        for b in (raw[:-1],raw+b"x"):
            with self.assertRaises(ValueError):capture(b)
    def test_roster(self):
        plan=json.loads((ROOT/"plan.json").read_text());got=copy.deepcopy(plan);got["extra"]=got["weight"]
        self.assertEqual(review(plan,got)["extra"],["extra"])
if __name__=="__main__":unittest.main()
