import hashlib,json,tempfile,unittest
from pathlib import Path
from packreceipt.uv_lock_review import observed_lock,review
class UVLock(unittest.TestCase):
    def test_exact_roster_and_bad_syntax(self):
        hash_value='a'*64;raw=('fixture==1.0 \\\n    --hash=sha256:'+hash_value+'\n').encode();expected={'fixture':{'version':'1.0','sha256':hash_value}}
        self.assertEqual(observed_lock(raw),expected);self.assertEqual(observed_lock(raw.replace(b'\n',b'\r\n')),expected)
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'plan.json';b=json.dumps(expected).encode();p.write_bytes(b);pin=hashlib.sha256(b).hexdigest()
            self.assertTrue(review(p,raw,pin)['matched']);self.assertFalse(review(p,raw.replace(b'1.0',b'2.0'),pin)['matched']);self.assertFalse(review(p,raw.replace(hash_value.encode(),b'b'*64),pin)['matched'])
            with self.assertRaises(ValueError):review(p,raw,'0'*64)
        for bad in (raw+raw,raw.replace(b'==',b'>='),raw+b'    --hash=sha256:'+b'b'*64+b'\n',raw.replace(b'fixture',b'fixture[extra]'),b'--index-url https://fixture.invalid\n'+raw):
            with self.assertRaises(ValueError):observed_lock(bad)
