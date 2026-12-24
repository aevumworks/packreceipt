import importlib.util
import unittest
from examples.bagit_scope_replay import replay


@unittest.skipUnless(importlib.util.find_spec('bagit'),'optional bagit-python dependency')
class BagItScopeTests(unittest.TestCase):
    def test_actual_bag_and_external_receipt(self):
        cases=replay()['cases']
        self.assertTrue(cases['control']['snapshot_matches'])
        self.assertTrue(cases['review_note']['bagit_valid'])
        self.assertEqual(cases['review_note']['counts']['added'],1)
        self.assertFalse(cases['review_note']['snapshot_matches'])
        self.assertFalse(cases['extra_payload']['bagit_valid'])
        self.assertEqual(cases['extra_payload']['counts']['added'],1)
        self.assertFalse(cases['changed_tag']['bagit_valid'])
        self.assertEqual(cases['changed_tag']['counts']['modified'],1)
