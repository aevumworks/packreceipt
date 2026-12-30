import hashlib,json,tempfile,unittest
from pathlib import Path
from copy import deepcopy
from packreceipt.tokenizer_capability import review_path,expected_windows,source_digest

class Test(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        root=Path(self.tmp.name);self.p=root/"plan.json";self.c=root/"capture.json"
        self.pair={"id":"p","inputs":["🧪 E","甲 E"],"ids":[0,1,0,1],"span":{"token_index":3,"source_index":1,"start":2,"end":3}}
        self.win={"id":"w","source":"a b c d e","full_ids":[10,11,12,13,14],"max_length":3,"stride":1,"direction":"right"}
        self.plan={"schema":"token-capability-plan-v1","pairs":[self.pair],"windows":[self.win]}
        self.p.write_text(json.dumps(self.plan),encoding="utf8");self.pin=hashlib.sha256(self.p.read_bytes()).hexdigest()
        self.capture={"schema":"token-capability-capture-v1","plan_sha256":self.pin,
                      "pairs":[{"id":"p","source_sha256":list(map(source_digest,self.pair["inputs"])),"ids":self.pair["ids"],"span":deepcopy(self.pair["span"])}],
                      "windows":[{"id":"w","source_sha256":source_digest(self.win["source"]),"full_ids":self.win["full_ids"],"leading_ids":[10,11,12],"windows":[[10,11,12],[12,13,14]]}]}

    def review(self):
        self.c.write_text(json.dumps(self.capture),encoding="utf8");return review_path(self.p,self.c,self.pin)

    def test_match(self):
        result=self.review();self.assertTrue(result["matched"]);self.assertEqual(result["rows"][1]["covered_positions"],5)
    def test_wrong_source_owner_even_same_token(self):
        self.capture["pairs"][0]["span"]["source_index"]=0
        r=self.review();self.assertFalse(r["matched"]);self.assertTrue(r["rows"][0]["ids_match"]);self.assertEqual(r["rows"][0]["span_status"],"different")
    def test_unavailable_distinct_from_difference(self):
        self.capture["pairs"][0]["span"]=None;self.capture["windows"][0]["windows"]=None
        r=self.review();self.assertFalse(r["matched"]);self.assertEqual(r["rows"][0]["span_status"],"unavailable")
        w=r["rows"][1];self.assertTrue(w["leading_match"]);self.assertEqual(w["window_status"],"unavailable");self.assertEqual(w["covered_positions"],3)
        self.capture["windows"][0]["windows"]=[[10,11,12]]
        self.assertEqual(self.review()["rows"][1]["window_status"],"different")
    def test_equal_count_wrong_order(self):
        self.capture["windows"][0]["windows"]=[[10,11,12],[12,14,13]]
        w=self.review()["rows"][1];self.assertEqual(w["covered_positions"],5);self.assertEqual(w["window_status"],"different")
    def test_pin_and_roster(self):
        self.capture["pairs"][0]["source_sha256"][1]="0"*64
        with self.assertRaises(ValueError):self.review()
        self.capture["pairs"]*=2
        with self.assertRaises(ValueError):self.review()
    def test_left_expected(self):
        self.assertEqual(expected_windows([1,2,3,4,5,6],3,1,"left"),[[4,5,6],[2,3,4],[1,2]])
        with self.assertRaises(ValueError):expected_windows([1,2,1],2,0,"right")

if __name__=="__main__":unittest.main()
