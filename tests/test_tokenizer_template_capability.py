import hashlib,json,tempfile,unittest
from pathlib import Path
from copy import deepcopy
from packreceipt.tokenizer_capability import review_path,expected_template_windows,source_digest

class Test(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.p=Path(t.name)/"plan.json";self.c=Path(t.name)/"candidate.json"
        self.win={"id":"w","source":"a b c d e","full_ids":[10,11,12,13,14],"max_length":5,"stride":1,"direction":"right","prefix_ids":[1],"suffix_ids":[2]}
        self.plan={"schema":"token-capability-plan-v2","pairs":[],"windows":[self.win]}
        self.p.write_bytes(json.dumps(self.plan).encode());self.pin=hashlib.sha256(self.p.read_bytes()).hexdigest()
        self.rows=[{"ids":[1,10,11,12,2],"special_mask":[1,0,0,0,1]},
                   {"ids":[1,12,13,14,2],"special_mask":[1,0,0,0,1]}]
        self.capture={"schema":"token-capability-capture-v2","plan_sha256":self.pin,"pairs":[],"windows":[{"id":"w","source_sha256":source_digest(self.win["source"]),"full_ids":self.win["full_ids"],"leading":deepcopy(self.rows[0]),"windows":deepcopy(self.rows)}]}
    def review(self):
        self.c.write_bytes(json.dumps(self.capture).encode());return review_path(self.p,self.c,self.pin)
    def test_matches(self):self.assertTrue(self.review()["matched"])
    def test_wrong_mask_same_ids(self):
        self.capture["windows"][0]["windows"][1]["special_mask"]=[0,0,0,0,1]
        r=self.review()["rows"][0];self.assertEqual(r["window_status"],"different");self.assertEqual(r["covered_positions"],5)
    def test_naive_full_coverage(self):
        rows=[{"ids":[1,10,11,12,13],"special_mask":[1,0,0,0,0]},{"ids":[13,14,2],"special_mask":[0,0,1]}]
        self.capture["windows"][0].update(leading=rows[0],windows=rows)
        r=self.review()["rows"][0];self.assertEqual(r["covered_positions"],5);self.assertEqual(r["window_status"],"different")
    def test_unavailable_mask(self):
        self.capture["windows"][0]["leading"]["special_mask"]=None;self.capture["windows"][0]["windows"][0]["special_mask"]=None
        r=self.review()["rows"][0];self.assertTrue(r["leading_ids_match"]);self.assertEqual(r["leading_mask_status"],"unavailable");self.assertEqual(r["window_status"],"unavailable")
        self.capture["windows"][0]["windows"]=None
        self.assertEqual(self.review()["rows"][0]["window_status"],"unavailable")
    def test_source_and_schema_binding(self):
        self.capture["schema"]="token-capability-capture-v1"
        with self.assertRaises(ValueError):self.review()
        self.capture["schema"]="token-capability-capture-v2";self.capture["windows"][0]["source_sha256"]="0"*64
        with self.assertRaises(ValueError):self.review()
    def test_special_budget(self):
        with self.assertRaises(ValueError):expected_template_windows([1,2,3],3,1,"right",[1],[9])
        with self.assertRaises(ValueError):expected_template_windows([4,5,6],2,0,"right",[1],[2])
        self.assertEqual(expected_template_windows([4,5,6,7],4,1,"left",[1],[2])[0],{"ids":[1,6,7,2],"special_mask":[1,0,0,1]})
if __name__=="__main__":unittest.main()
