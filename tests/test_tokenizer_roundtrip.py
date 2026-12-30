import unittest
from packreceipt.tokenizer_roundtrip import compare_ids
class TestRoundtrip(unittest.TestCase):
    def test_compare(self):
        self.assertTrue(compare_ids([[1,2],[]],[[1,2],[]])["matches"])
        self.assertEqual(compare_ids([[1,2],[3]],[[2,1],[3]])["different_probes"],[0])
    def test_reject(self):
        for a,b in (([[True]],[[1]]),([[-1]],[[0]]),([[2**32]],[[0]]),([[1]],[[1],[2]])):
            with self.assertRaises(ValueError):compare_ids(a,b)

    def test_pinned_capture(self):
        from pathlib import Path
        from packreceipt.tokenizer_roundtrip import review_path
        root=Path(__file__).resolve().parents[1]/"examples"
        for v,pin,n in (("0.23.2","fec286aadd21ffcaf0e132d3e8b9e54f108b74763f62b451209facf362f39689",8),("1.0.1","defa35ac3222261c05320b8f5f351f3cb24b7235eb64f3bbf3460cbe20240c2d",0)):
            p=root/f"tokenizer-roundtrip-{v}-plan.json";c=root/f"tokenizer-roundtrip-{v}-capture.json"
            self.assertEqual(review_path(p,c,pin)["different_probes"],n)
            with self.assertRaises(ValueError):review_path(p,c,"0"*64)


    def test_exact_canonical_probe_digest(self):
        from hashlib import sha256
        import json
        from packreceipt.tokenizer_roundtrip import _probe_digest
        strings=["","abc","中文","é","🦤","\ud800","\udfff","\x00",
                 '\"\\', "\r\n", "e\u0301"]
        for n in (0,1,2,63,256,1000,10000):
            probes=[strings[i%len(strings)] for i in range(n)]
            expected=sha256(json.dumps(probes,ensure_ascii=True,
                                       separators=(",",":")).encode("ascii")).hexdigest()
            self.assertEqual(_probe_digest(probes),expected)
        for n in (127,128,129):
            probes=["🦤"*n]*513
            self.assertEqual(_probe_digest(probes),sha256(json.dumps(
                probes,ensure_ascii=True,separators=(",",":")).encode("ascii")).hexdigest())
        long=["🦤"*10000,"中文"*5000,"a"*10000]
        self.assertEqual(_probe_digest(long),sha256(json.dumps(
            long,ensure_ascii=True,separators=(",",":")).encode("ascii")).hexdigest())


    def test_large_approved_unicode_capture(self):
        import hashlib,json,tempfile
        from pathlib import Path
        from packreceipt.tokenizer_roundtrip import review_path
        probes=["a中文🦤\n"*600]*600
        ids=[[1,2]]*len(probes)
        plan={"schema":"token-roundtrip-plan-v1",
              "cases":[{"id":"example","probes":probes,"ids":ids}]}
        raw=json.dumps(plan,ensure_ascii=False,separators=(",",":")).encode()
        pin=hashlib.sha256(raw).hexdigest()
        binding=hashlib.sha256(json.dumps(probes,ensure_ascii=True,
                                          separators=(",",":")).encode("ascii")).hexdigest()
        capture={"schema":"token-roundtrip-capture-v1","plan_sha256":pin,
                 "cases":[{"id":"example","probe_sha256":binding,"ids":ids}]}
        with tempfile.TemporaryDirectory() as d:
            p,c=Path(d)/"approved.json",Path(d)/"observed.json"
            p.write_bytes(raw)
            c.write_text(json.dumps(capture),encoding="utf-8")
            r=review_path(p,c,pin)
            self.assertTrue(r["matched"])
            self.assertEqual(r["probes"],600)
            capture["cases"][0]["probe_sha256"]="0"*64
            c.write_text(json.dumps(capture),encoding="utf-8")
            with self.assertRaises(ValueError):review_path(p,c,pin)
            self.assertEqual(p.read_bytes(),raw)
