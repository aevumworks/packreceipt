import copy
import unittest
from examples.chat_token_review import cases_checked, review, unique_pairs

REPORT = {"schema": "packreceipt.chat-token.v1", "cases": [
    {"id": "a", "case_sha256": "1"*64, "rendered_sha256": "2"*64,
     "token_ids_sha256": "3"*64, "token_count": 9}]}


class ChatTokenReviewTests(unittest.TestCase):
    def test_same_count_changed_tokens(self):
        self.assertTrue(review(REPORT, copy.deepcopy(REPORT))["matched"])
        changed = copy.deepcopy(REPORT)
        changed["cases"][0]["token_ids_sha256"] = "4"*64
        self.assertEqual(review(REPORT, changed)["issues"], [{"id": "a", "difference": "token_ids_sha256"}])

    def test_changed_fixture_and_missing_case(self):
        changed = copy.deepcopy(REPORT)
        changed["cases"][0]["id"] = "b"
        self.assertEqual(len(review(REPORT, changed)["issues"]), 2)
        changed["cases"].append(copy.deepcopy(changed["cases"][0]))
        with self.assertRaises(ValueError):
            review(REPORT, changed)
        with self.assertRaises(ValueError):
            unique_pairs([("a", False), ("a", True)])

    def test_explicit_settings(self):
        c = {"id": "a", "messages": [{"role": "user", "content": "x"}],
             "add_generation_prompt": True, "enable_thinking": False}
        self.assertEqual(cases_checked([c]), [c])
        with self.assertRaises(ValueError):
            cases_checked([c, c])
        c["enable_thinking"] = "false"
        with self.assertRaises(ValueError):
            cases_checked([c])
