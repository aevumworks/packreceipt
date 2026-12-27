import json
from pathlib import Path
import unittest


class GLTFDefaultSceneObservationTest(unittest.TestCase):
    def test_recorded_native_contract_and_transport_are_independent(self):
        path=Path(__file__).resolve().parents[1]/"examples/gltf-default-scene-observed.json"
        report=json.loads(path.read_text())
        self.assertEqual(report["three"],"0.182.0")
        self.assertEqual(len(report["geometry_bin_sha256"]),64)
        cases=report["cases"]
        self.assertEqual({k for k,v in cases.items() if v["contract"]=="match"},{"baseline","reordered"})
        self.assertEqual({k for k,v in cases.items() if v["contract"]=="unverified"},{"missing_default","missing_after_reorder"})
        for name,row in cases.items():
            with self.subTest(name=name):
                self.assertEqual(row["all"],[[3,3],[4,6]])
                self.assertTrue(row["same_bin"])
        self.assertEqual(cases["wrong_default"]["selected"],[3,3])
        self.assertEqual(cases["missing_after_reorder"]["selected"],[4,6])
        self.assertFalse(cases["missing_after_reorder"]["explicit"])
        self.assertEqual(report["transfer"],{"scan_approved":0,"scan_wrong":0,
                                             "received_against_wrong_freeze":0,
                                             "received_against_approved_freeze":1})
