import hashlib,json,sys,tempfile,unittest,subprocess
from pathlib import Path
from examples.overflow_window_receipt import compare,observe

class OverflowTests(unittest.TestCase):
    def test_owner_offsets_and_cli(self):
        a=[dict(source_id="a",window=0,input_ids=[1,2],offset_mapping=[[0,1],[2,3]]),
           dict(source_id="b",window=0,input_ids=[1,2],offset_mapping=[[0,1],[2,3]])]
        swapped=[{**r,"source_id":s} for r,s in zip(a,["b","a"])]
        r=compare(observe(a),observe(swapped))
        self.assertFalse(r["matched"]);self.assertTrue(r["same_ordered_token_payloads"]);self.assertTrue(r["same_ordered_offsets"])
        with self.assertRaises(ValueError):observe([a[0],a[0]])
        with self.assertRaises(ValueError):observe([{**a[0],"offset_mapping":[[1,0],[2,3]]}])
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/"a.json";q=Path(td)/"b.json"
            p.write_bytes(json.dumps(a).encode());q.write_bytes(json.dumps(swapped).encode())
            pin=hashlib.sha256(p.read_bytes()).hexdigest()
            cli=[sys.executable,"-S","-B","-m","examples.overflow_window_receipt",str(p)]
            for path,sha,status in ((p,pin,0),(q,pin,1),(p,"0"*64,2)):
                self.assertEqual(subprocess.run(cli+[str(path),"--require-approved-sha256",sha],capture_output=True).returncode,status)
