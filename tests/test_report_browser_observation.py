"""Check the frozen native observation against the predeclared acceptance."""
import json
from pathlib import Path
import unittest

ROOT=Path(__file__).resolve().parents[1]


class BrowserObservationTest(unittest.TestCase):
    def test_frozen_native_search_and_filter_counts(self):
        r=json.loads((ROOT/'examples'/'observed-report-browser.json').read_text(encoding='utf-8'))
        expected=[r'A\rB.txt',r'A\nB.txt',r'A\tB.txt','A B.txt',r'A\u202eB.txt']
        self.assertEqual(r['query_hits'],[{'query':q,'label':q,'count':1} for q in expected])
        self.assertEqual([r['initial_changes'],r['no_match'],r['all_files'],r['changes_again']],[5,0,6,5])
        self.assertRegex(r['chrome'],r'^\d+\.\d+\.\d+\.\d+$')
