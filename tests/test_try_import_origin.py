import unittest
from examples.try_import_origin import trial

class ImportTrialTests(unittest.TestCase):
    def test_no_install_full_import_trial(self):
        r=trial()
        self.assertTrue(r["trial_ok"]);self.assertEqual(r["verdict_count"],9)
        self.assertEqual([x["exit"] for x in r["cases"]],[2,0,2,0,1,1,0,2,1])
        self.assertEqual(r["installed_packages"],0);self.assertEqual(r["executed_payloads"],0)
