import hashlib,json,struct,tempfile,unittest
from pathlib import Path
from packreceipt.safetensors_index_review import header,review

def make(path,name,value=b'\0'*4):
    raw=json.dumps({name:{"dtype":"F32","shape":[1],"data_offsets":[0,4]}}).encode()
    path.write_bytes(struct.pack("<Q",len(raw))+raw+value)
class ShardReceipt(unittest.TestCase):
    def test_exact_roster_and_wrong_owner(self):
        with tempfile.TemporaryDirectory() as tmp:
            a=Path(tmp)/"a.safetensors";b=Path(tmp)/"b.safetensors"
            make(a,"x");make(b,"y")
            for m,ok in [({"x":a.name,"y":b.name},True),({"x":b.name,"y":a.name},False)]:
                raw=json.dumps({"metadata":{"total_size":8},"weight_map":m}).encode()
                r=review(raw,[a,b],hashlib.sha256(raw).hexdigest())
                self.assertEqual(r["matches"],ok);self.assertEqual(r["payload_bytes_read"],0);self.assertEqual(r["declared_payload_bytes"],8)
    def test_truncated_but_no_payload_read(self):
        with tempfile.TemporaryDirectory() as tmp:
            a=Path(tmp)/"a.safetensors";make(a,"x",b'\0'*3)
            with self.assertRaises(ValueError):header(a)
    def test_pin_duplicate_keys_and_path_roster(self):
        with tempfile.TemporaryDirectory() as tmp:
            a=Path(tmp)/"a.safetensors";make(a,"x")
            raw=b'{"weight_map":{"x":"a.safetensors","x":"a.safetensors"}}'
            with self.assertRaises(ValueError):review(raw,[a],hashlib.sha256(raw).hexdigest())
            raw=b'{"weight_map":{"x":"a.safetensors"}}'
            with self.assertRaises(ValueError):review(raw,[a],"0"*64)
            with self.assertRaises(ValueError):review(raw,[a,a],hashlib.sha256(raw).hexdigest())
    def test_ambiguous_casefold(self):
        raw=b'{"weight_map":{"x":"a.safetensors","y":"A.safetensors"}}'
        with self.assertRaises(ValueError):review(raw,[],hashlib.sha256(raw).hexdigest())
