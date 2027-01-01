import hashlib,json,tempfile,unittest,subprocess,sys
from pathlib import Path
from examples.research_delivery_gate import (parse,review_result_binding,verify,
    pinned_module,CUE_SOURCE,CUE_SHA,RANK_SOURCE,RANK_SHA,render_html)
from packreceipt.core import scan

class ResultBindingTests(unittest.TestCase):
    def test_exact_types_and_values(self):
        for left,right in [('{"x":true}','{"x":1}'),('{"x":1}','{"x":1.0}'),
                           ('{"x":9007199254740993}','{"x":9007199254740992}'),
                           ('{"x":0.10000000000000001}','{"x":0.1}')]:
            nb={"cells":[{"cell_type":"code","id":"r","outputs":[{"output_type":"stream","name":"stdout","text":[left,"\n"]}]}]}
            self.assertTrue(review_result_binding(nb,parse(left.encode(),exact=True),{"cell_id":"r"})["matches"])
            self.assertEqual(review_result_binding(nb,parse(right.encode(),exact=True),{"cell_id":"r"})["status"],"different")
    def test_unavailable_not_guessed(self):
        for outputs in ([],[{"output_type":"stream","name":"stderr","text":'{"x":1}'}],
            [{"output_type":"stream","name":"stdout","text":'{"x":1,"x":2}'}],
            [{"output_type":"stream","name":"stdout","text":'{"x":1}'},{"output_type":"stream","name":"stdout","text":'{"x":2}'}]):
            n={"cells":[{"cell_type":"code","id":"r","outputs":outputs}]}
            self.assertEqual(review_result_binding(n,{"x":1},{"cell_id":"r"})["status"],"unavailable")
    def test_wrong_result_frozen_before_delivery(self):
        cue=pinned_module(CUE_SOURCE,CUE_SHA,"test_cue");rank=pinned_module(RANK_SOURCE,RANK_SHA,"test_rank")
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/"candidate";root.mkdir();nb={"nbformat":4,"cells":[{"cell_type":"code","id":"r","source":"print('{\\\"score\\\":6}')","outputs":[{"output_type":"stream","name":"stdout","text":'{"score":6}\n'}]}]}
            context="a"*64;plan={"context_sha256":context,"cells":[{"id":"r","depends_on":[]}]}
            draws=[{"worker_id":"x","draws":1,"context_sha256":context,"sha256":"b"*64}]
            for name,value in [("notebook.ipynb",nb),("samples.json",draws)]:
                (root/name).write_text(json.dumps(value))
            for score in (6,7):
                (root/"result.json").write_text(json.dumps({"score":score}))
                c={"manifest":scan(root),"notebook_plan":plan,"notebook_receipts":cue.current(nb,plan),
                   "draw_plan":{"worker_ids":["x"],"draws_per_worker":1,"context_sha256":context}}
                def check(contract):
                    raw=json.dumps(contract).encode()
                    return verify(raw,hashlib.sha256(raw).hexdigest(),root,cue,rank)
                self.assertTrue(check(c)["accepted"])
                c["result_binding"]={"cell_id":"r"}
                r=check(c)
                self.assertTrue(r["gates"]["delivery_matches"])
                self.assertEqual(r["accepted"],score==6)
                self.assertIn("6 declared gates",render_html(r))
                contract=Path(d)/"approved.json";raw=json.dumps(c).encode();contract.write_bytes(raw)
                cmd=[sys.executable,"-S","-B","-m","examples.research_delivery_gate",str(contract),str(root),"--require-contract-sha256",hashlib.sha256(raw).hexdigest()]
                cli=subprocess.run(cmd,capture_output=True,text=True)
                self.assertEqual(cli.returncode,0 if score==6 else 1)
                self.assertEqual(json.loads(cli.stdout),r)
