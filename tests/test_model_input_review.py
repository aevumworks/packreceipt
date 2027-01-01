import unittest
from examples.try_model_input_review import trial
class ModelInputReview(unittest.TestCase):
    def test_matrix(self):
        r=trial()
        self.assertTrue(r["trial_ok"])
        self.assertEqual([x["exit"] for x in r["cases"]],[0,1,2,1,1,2,2,2,2])
    def test_approved_plan_cannot_be_mixed(self):
        import tempfile,json,hashlib
        from pathlib import Path
        from packreceipt.model_input_review import review
        from examples.try_safetensors_index import fixture
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);a=root/"a.safetensors";a.write_bytes(fixture("x",1))
            idx=root/"index.json";idx.write_text('{"weight_map":{"x":"a.safetensors"}}')
            rt=root/"runtime.json";rt.write_text('{"schema":"uv-runtime-roster-v1","modules":{"fixture":[{"name":"approved","version":"1"}]}}')
            plan=root/"plan.json";h=lambda x:hashlib.sha256(x.read_bytes()).hexdigest()
            plan.write_text(json.dumps({"schema":"model-input-review-v1","index_sha256":h(idx),"runtime_contract_sha256":h(rt),"shards":[a.name]}))
            pin=h(plan);rt.write_text('{"schema":"uv-runtime-roster-v1","modules":{"fixture":[{"name":"different","version":"1"}]}}')
            metadata=root/"metadata.json";metadata.write_text('{"schema":{"version":"preview"},"environment":{"packages":{}},"resolution":{},"modules":{}}')
            r=review(plan,idx,[a],rt,metadata,pin)
            self.assertEqual(r["weights"]["status"],"match")
            self.assertEqual(r["runtime"]["status"],"unavailable")
            self.assertEqual(r["exit_code"],2)
