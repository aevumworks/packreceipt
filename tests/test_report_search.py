"""Execute the shipped filter logic against parsed generated HTML attributes."""
import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
import shutil
import subprocess
import unittest

from packreceipt.core import SCHEMA, compare
from packreceipt.report import render


class Rows(HTMLParser):
    def __init__(self):
        super().__init__()
        self.rows = []

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag == "details" and "file-row" in values.get("class", "").split():
            self.rows.append({"kind": values["data-kind"],
                              "search": values["data-search"],
                              "searchOriginal": values.get("data-search-original", "")})


# Only minimal DOM methods used by report.js; no browser/rendering claims.
HARNESS = """
const fs = require('fs'), vm = require('vm');
const fixture = JSON.parse(fs.readFileSync(0,'utf8'));
const rows = fixture.rows.map(dataset => ({dataset,hidden:false}));
let input;
const search = {value:'',addEventListener:(event,fn)=>{input=fn;}};
const counter = {dataset:{prefix:'shown',of:'of',total:String(rows.length)}};
const empty = {}, print = {addEventListener(){}};
const document = {
  querySelectorAll: selector => selector === '.file-row' ? rows : [],
  querySelector: selector => ({'#search':search,'#visible-count':counter,
                              '#empty':empty,'#print':print})[selector]
};
vm.runInNewContext(fixture.script,{document,window:{print(){}}});
const result = fixture.queries.map(query => {
  search.value=query; input();
  return rows.filter(row=>!row.hidden).map(row=>row.dataset.search);
});
console.log(JSON.stringify(result));
"""


def manifest(entries):
    return {"schema": SCHEMA, "algorithm": "sha256", "label": "fixture",
            "files": [{"path": path, "size": len(data),
                       "sha256": hashlib.sha256(data).hexdigest()}
                      for path, data in entries]}


@unittest.skipUnless(shutil.which("node"), "requires Node for the filter logic")
class ReportSearchTests(unittest.TestCase):
    def test_literal_and_folded_file_names_remain_searchable(self):
        before = manifest([("Straße & Notiz.txt", b"a"), ("海报.txt", b"b"),
                           ("OLD-ß.txt", b"c"), ("ǰ.txt", b"d")])
        after = manifest([("Straße & Notiz.txt", b"x"), ("海报.txt", b"y"),
                          ("NEW-ß.txt", b"c"), ("ǰ.txt", b"z")])
        parsed = Rows()
        parsed.feed(render(compare(before, after), changes_only=True))
        script = (Path(__file__).resolve().parents[1] / "packreceipt/report.js").read_text(encoding="utf-8")
        queries = ["Straße & Notiz.txt", "STRASSE & NOTIZ.TXT", "海报.txt",
                   "OLD-ß.txt", "NEW-ß.txt", "ǰ.txt", "no such name"]
        proc = subprocess.run(["node", "-e", HARNESS],
                              input=json.dumps({"rows": parsed.rows, "script": script,
                                                "queries": queries}),
                              text=True, capture_output=True, check=True)
        hits = json.loads(proc.stdout)
        self.assertEqual([len(rows) for rows in hits], [1, 1, 1, 1, 1, 1, 0])
        self.assertEqual(hits[0], hits[1])
        self.assertEqual(hits[3], hits[4])

    def test_control_character_paths_stay_distinct_and_searchable(self):
        paths = ["A\rB.txt", "A\nB.txt", "A\tB.txt", "A B.txt", "A\u202eB.txt"]
        expected = [r"A\rB.txt", r"A\nB.txt", r"A\tB.txt", "A B.txt", r"A\u202eB.txt"]
        result = compare(manifest([]), manifest([(p, b"x") for p in paths]))
        before = json.dumps(result, sort_keys=True)
        document = render(result)
        parsed = Rows(); parsed.feed(document)
        self.assertEqual(len({row["search"] for row in parsed.rows}), 5)
        for spelling in expected:
            self.assertIn(spelling, document)
        self.assertIn("JSON retains the original paths", document)
        self.assertNotIn("\u202e", document)
        self.assertEqual(json.dumps(result, sort_keys=True), before)
        self.assertEqual({row["after"]["path"] for row in result["files"]}, set(paths))
        script = (Path(__file__).resolve().parents[1] / "packreceipt/report.js").read_text(encoding="utf-8")
        run = subprocess.run(["node", "-e", HARNESS],
                             input=json.dumps({"rows": parsed.rows, "script": script,
                                               "queries": expected}), text=True, capture_output=True, check=True)
        self.assertEqual(json.loads(run.stdout), [[name.lower()] for name in expected])
