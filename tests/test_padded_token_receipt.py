import hashlib,json,tempfile,unittest
from pathlib import Path
from packreceipt.padded_token_review import observe,review,main

def row(id,ids,mask):return {"id":id,"input_ids":ids,"attention_mask":mask}
class PadReceiptTests(unittest.TestCase):
    def test_mask_and_order_independent(self):
        left=[row("a",[0,0,2],[0,0,1]),row("b",[1,2,3],[1,1,1])]
        a=observe(left)
        right=observe([row("a",[2,0,0],[1,0,0]),left[1]])
        wrong=observe([row("a",[0,0,2],[1,0,0]),left[1]])
        self.assertEqual(a["rows"][0]["active_token_sha256"],right["rows"][0]["active_token_sha256"])
        self.assertFalse(review(a,right)["matched"])
        self.assertEqual(a["rows"][0]["token_sha256"],wrong["rows"][0]["token_sha256"])
        self.assertNotEqual(a["rows"][0]["active_token_sha256"],wrong["rows"][0]["active_token_sha256"])
        self.assertEqual(review(a,observe(list(reversed(left))))["issues"],[{"difference":"row_order_or_membership"}])
    def test_reject_bad_masks(self):
        for bad in [row("a",[1],[True]),row("a",[1],[0]),row("a",[1,2],[1]),row("a",[True],[1])]:
            with self.assertRaises(ValueError):observe([bad])
        with self.assertRaises(ValueError):observe([row("a",[1],[1]),row("b",[1,2],[1,1])])
    def test_cli_pin_and_changed_mask(self):
        import contextlib,io
        with tempfile.TemporaryDirectory() as d:
            a=Path(d)/"a.json";b=Path(d)/"b.json"
            a.write_text(json.dumps(observe([row("a",[0,2],[0,1])])))
            b.write_text(a.read_text())
            pin=hashlib.sha256(a.read_bytes()).hexdigest()
            args=[str(a),str(b),"--require-approved-sha256",pin]
            with contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(main(args),0)
                b.write_text(json.dumps(observe([row("a",[0,2],[1,0])])))
                self.assertEqual(main(args),1)
                self.assertEqual(main(args[:-1]+["0"*64]),2)
