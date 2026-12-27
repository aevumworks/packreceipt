import unittest
from examples.gltf_variant_replay import APPROVED, controls, graph, replay


class VariantReplayTests(unittest.TestCase):
    def test_variant_names_not_indices(self):
        cases = controls()
        for doc in cases.values():
            self.assertEqual(graph(doc)["default"], APPROVED["default"])
            for field in ("buffers", "bufferViews", "accessors", "images", "textures", "materials"):
                self.assertEqual(doc[field], cases["approved"][field])
        self.assertEqual(graph(cases["reindexed"]), APPROVED)
        self.assertEqual(graph(cases["swapped"])["beach"], "street.png")
        self.assertEqual(graph(cases["swapped"])["street"], "beach.png")
        self.assertEqual([r["matches_approval"] for r in replay()["graph"].values()],
                         [True, False, True])
