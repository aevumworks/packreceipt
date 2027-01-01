import unittest
from examples.try_safetensors_index import trial

class PortableModelTrial(unittest.TestCase):
    def test_no_install(self):
        r=trial()
        self.assertTrue(r["trial_ok"])
        self.assertEqual([x["exit"] for x in r["cases"]],[0,1,1,2,2])
