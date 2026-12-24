"""Verify the structure of the actual HTML output with real folder scans."""
from html.parser import HTMLParser
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from packreceipt.core import compare, scan
from packreceipt.report import render


class Groups(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.groups = []
        self.in_group = False
        self.item = None

    def handle_starttag(self, tag, attrs):
        if tag == "details" and dict(attrs).get("class") == "ambiguity-group":
            self.in_group = True
            self.groups.append([])
        if self.in_group and tag == "li":
            self.item = ""

    def handle_data(self, data):
        if self.item is not None:
            self.item += data

    def handle_endtag(self, tag):
        if self.in_group and tag == "li":
            self.groups[-1].append(self.item)
            self.item = None
        if tag == "details":
            self.in_group = False


class AmbiguityReportTests(unittest.TestCase):
    def test_actual_folder_groups_remain_added_removed(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            old, new = root / "old", root / "new"
            old.mkdir()
            new.mkdir()
            for name, data in [("甲&稿.pdf", b"a"), ("乙.pdf", b"a"), ("b1", b"b"), ("keep", b"k")]:
                (old / name).write_bytes(data)
            for name, data in [("新甲.pdf", b"a"), ("new-b1", b"b"), ("new-b2", b"b"), ("keep", b"k")]:
                (new / name).write_bytes(data)
            result = compare(scan(old), scan(new))
            self.assertEqual(result["counts"], {"modified":0, "moved":0, "added":3,
                                                 "removed":3, "unchanged":1})
            self.assertFalse(result["matches"])
            expected = [g["removed"] + g["added"] for g in result["ambiguous_content_groups"]]
            self.assertEqual(len(expected), 2)
            for lang in ("en", "zh"):
                for compact in (False, True):
                    html = render(result, lang, changes_only=compact)
                    parser = Groups()
                    parser.feed(html)
                    self.assertEqual(parser.groups, expected)
                    self.assertEqual(html.count('class="file-row '), 6 if compact else 7)
                    self.assertIn("甲&amp;稿.pdf", html)
            self.assertNotIn('class="ambiguity-panel"', render(compare(scan(old), scan(old))))
