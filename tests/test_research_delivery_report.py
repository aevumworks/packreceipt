import hashlib,json,subprocess,sys,tempfile,unittest
from html.parser import HTMLParser
from pathlib import Path
from examples.research_delivery_gate import render_html,pinned_module,CUE_SOURCE,CUE_SHA
from packreceipt.core import scan

class Parser(HTMLParser):
    def __init__(self):
        super().__init__();self.tags=[];self.text=[]
    def handle_starttag(self,tag,attrs):self.tags.append(tag)
    def handle_data(self,data):self.text.append(data)

class ResearchReportTests(unittest.TestCase):
    def test_html_escapes_all_labels_and_keeps_missing_evidence(self):
        from examples.research_delivery_gate import GATE_LABELS
        result={"accepted":False,"gates":{k:False for k in GATE_LABELS},
                "notebook":{"cells":[{"id":"<script>example</script>","status":"input_changed"}]},
                "draw_blocks":None}
        html=render_html(result); p=Parser();p.feed(html)
        self.assertNotIn("script",p.tags);self.assertIn("<script>example</script>",p.text)
        self.assertIn("Resampling evidence unavailable.",p.text)
        self.assertIn("Review required",p.text)

    def test_cli_same_verdicts_and_no_candidate_mutation(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);candidate=root/"candidate";candidate.mkdir()
            nb={"nbformat":4,"cells":[{"id":"test","cell_type":"code","source":"print(1)","outputs":[]}]}
            plan={"context_sha256":"a"*64,"cells":[{"id":"test","depends_on":[]}]}
            cue=pinned_module(CUE_SOURCE,CUE_SHA,"test_cue")
            receipts=cue.current(nb,plan)
            draws=[{"worker_id":"a","draws":1,"context_sha256":"a"*64,"sha256":"b"*64}]
            for n,x in [("notebook.ipynb",nb),("samples.json",draws),("result.json",{"score":1})]:
                (candidate/n).write_text(json.dumps(x))
            contract=root/"approved.json"
            contract.write_text(json.dumps({"manifest":scan(candidate),"notebook_plan":plan,
                "notebook_receipts":receipts,"draw_plan":{"worker_ids":["a"],"draws_per_worker":1,"context_sha256":"a"*64}}))
            cmd=[sys.executable,"-S","-B","-m","examples.research_delivery_gate",str(contract),str(candidate),"--require-contract-sha256",hashlib.sha256(contract.read_bytes()).hexdigest()]
            for mode in ("valid","stale"):
                if mode=="stale":
                    nb["cells"][0]["source"]="print(2)"
                    (candidate/"notebook.ipynb").write_text(json.dumps(nb))
                before={p.name:p.read_bytes() for p in candidate.iterdir()}
                j=subprocess.run(cmd,capture_output=True,text=True)
                h=subprocess.run(cmd+["--format","html"],capture_output=True,text=True)
                self.assertEqual(j.returncode,h.returncode)
                self.assertEqual(j.returncode,0 if mode=="valid" else 1)
                parser=Parser();parser.feed(h.stdout)
                self.assertIn("Accepted" if mode=="valid" else "Review required",parser.text)
                self.assertEqual(before,{p.name:p.read_bytes() for p in candidate.iterdir()})
