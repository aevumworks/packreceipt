import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from examples.generation_stop_review import review,stop_index,eos_ids


class GenerationStopTests(unittest.TestCase):
    def test_missing_added_and_order_independent(self):
        a={"eos_token_id":[2,4]}
        self.assertTrue(review(a,{"eos_token_id":[4,2]})["matched"])
        self.assertEqual(review(a,{"eos_token_id":2})["missing_ids"],[4])
        self.assertEqual(review(a,{"eos_token_id":[2,4,7]})["unexpected_ids"],[7])
        self.assertEqual(stop_index([1,4,3,2],a),1)
        self.assertEqual(stop_index([1,4,3,2],{"eos_token_id":2}),3)
        self.assertIsNone(stop_index([1,3],a))

    def test_invalid_declarations(self):
        for config in ({}, {"eos_token_id":True}, {"eos_token_id":[2,2]},
                       {"eos_token_id":[]}, {"eos_token_id":[-1]}, {"eos_token_id":None}):
            with self.assertRaises(ValueError):eos_ids(config)

    def test_cli_pins(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);a=root/"approved.json";b=root/"candidate.json"
            a.write_bytes(b'{"eos_token_id":[2,4]}')
            pin=hashlib.sha256(a.read_bytes()).hexdigest()
            def run(p):
                return subprocess.run([sys.executable,"-S","-B","-m","examples.generation_stop_review",
                    str(a),str(b),"--require-approved-sha256",p],capture_output=True)
            b.write_bytes(b'{"eos_token_id":2}')
            self.assertEqual(run(pin).returncode,1)
            b.write_bytes(a.read_bytes())
            self.assertEqual(run(pin).returncode,0)
            self.assertEqual(run("0"*64).returncode,2)
            b.write_bytes(b'{"eos_token_id":2,"eos_token_id":4}')
            self.assertEqual(run(pin).returncode,2)
