import unittest
from examples.line_ending_review import classify


class LineEndingReviewTests(unittest.TestCase):
    def test_only_crlf_normalized_in_selected_utf8_text(self):
        a="Header\n鹈鶘\n".encode("utf-8")
        b=a.replace(b"\n",b"\r\n")
        self.assertEqual(classify(a,b),{
            "same_exact_bytes":False,"same_after_crlf_to_lf":True,"classification":"crlf_only"})
        self.assertEqual(classify(b,b)["classification"],"byte_identical")

    def test_other_text_edits_are_not_hidden(self):
        for a,b in ((b"a\r",b"a\n"),(b"a",b"a\n"),(b"a \n",b"a\n"),
                    (b"\xef\xbb\xbfa\n",b"a\n"),(b"a\r\n",b"b\n")):
            self.assertEqual(classify(a,b)["classification"],"other_text_difference")

    def test_invalid_utf8_or_nul_not_claimed_equivalent(self):
        for raw in (b"\xff",b"a\x00b"):
            with self.assertRaises(ValueError):
                classify(raw,raw)
