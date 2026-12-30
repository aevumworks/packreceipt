import hashlib,json,tempfile,unittest
from pathlib import Path
from packreceipt.padded_token_review import observe,review,main,run_capture
from argparse import Namespace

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

    def test_capture_pin_no_raw_tokens_and_invalid_shape(self):
        import io,contextlib
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"capture.json"
            rows=[row("a",[151643,77,151643],[0,1,1])]
            raw=json.dumps({"schema":"packreceipt.padded-token-capture.v1","rows":rows}).encode()
            p.write_bytes(raw);pin=hashlib.sha256(raw).hexdigest()
            args=Namespace(capture=p,require_input_sha256=pin)
            out=io.StringIO()
            with contextlib.redirect_stdout(out),contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(run_capture(args),0)
            self.assertEqual(json.loads(out.getvalue()),observe(rows))
            self.assertNotIn("input_ids",out.getvalue())
            self.assertNotIn("attention_mask",out.getvalue())
            self.assertEqual(p.read_bytes(),raw)
            with contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(run_capture(Namespace(capture=p,require_input_sha256="0"*64)),2)
                p.write_bytes(b'{"schema":"x","schema":"y"}')
                self.assertEqual(run_capture(Namespace(capture=p,require_input_sha256=None)),2)

    def test_reject_contradictory_fully_active_summary(self):
        a=observe([row("a",[1,2],[1,1])])
        for change in ({"terminal_active":False},{"active_token_sha256":"0"*64}):
            bad={"schema":a["schema"],"rows":[dict(a["rows"][0],**change)]}
            with self.assertRaises(ValueError):review(a,bad)

    def test_chunk_boundaries_match_independent_canonical_json(self):
        import random
        rng=random.Random(42)
        for n in (1,4095,4096,4097,8192,8193,100000):
            ids=[rng.randrange(2**32) for _ in range(n)]
            for mask in ([1]*n, [0]*(n-1)+[1],
                         [int(i==0 or i%8192==0) for i in range(n)],
                         [int(i==0 or rng.randrange(3)==0) for i in range(n)]):
                with self.subTest(n=n,active=sum(mask)):
                    out=observe([row("x",ids,mask)])["rows"][0]
                    independent=lambda x:hashlib.sha256(
                        json.dumps(x,separators=(",",":"),sort_keys=True,ensure_ascii=False).encode()
                    ).hexdigest()
                    self.assertEqual(out["token_sha256"],independent(ids))
                    self.assertEqual(out["mask_sha256"],independent(mask))
                    self.assertEqual(out["active_token_sha256"],independent([x for x,m in zip(ids,mask) if m]))
                    self.assertEqual(out["active_count"],sum(mask))
                    self.assertEqual(out["terminal_active"],bool(mask[-1]))
