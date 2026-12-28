import hashlib
from pathlib import Path
import struct
import tempfile
import unittest

from examples.public_gguf_header_replay import tensor
from packreceipt.gguf_shard_review import review


def shard(index, name, marker=0, total=2, count=2):
    def kv(key, kind, payload):
        key=key.encode()
        return struct.pack("<Q",len(key))+key+struct.pack("<I",kind)+payload
    h=b"GGUF"+struct.pack("<IQQ",3,1,3)
    h+=kv("split.no",2,struct.pack("<H",index))
    h+=kv("split.count",2,struct.pack("<H",count))
    h+=kv("split.tensors.count",5,struct.pack("<i",total))
    h+=tensor(name,0)
    return h+b"\0"*(-len(h)%32)+bytes([marker])*32


class ShardReviewTests(unittest.TestCase):
    def test_structure_and_identity(self):
        with tempfile.TemporaryDirectory() as d:
            a=Path(d)/"x-00001-of-00002.gguf"
            b=Path(d)/"x-00002-of-00002.gguf"
            a.write_bytes(shard(0,"a")); b.write_bytes(shard(1,"b"))
            pins={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (a,b)}
            self.assertIsNone(review(a)["identity_ok"])
            self.assertTrue(review(a,pins)["identity_ok"])
            b.write_bytes(shard(1,"b",marker=1))
            r=review(a,pins)
            self.assertTrue(r["structure_ok"]);self.assertFalse(r["identity_ok"])
            self.assertEqual(r["identity_mismatches"],[b.name])
            for invalid in (shard(0,"b"),shard(1,"a"),shard(1,"b",total=3),shard(1,"b",count=3)):
                b.write_bytes(invalid)
                self.assertFalse(review(a,pins)["structure_ok"])
            b.unlink()
            self.assertFalse(review(a)["structure_ok"])
            with self.assertRaises(ValueError):review(b)
            with self.assertRaises(ValueError):review(a,{a.name:pins[a.name]})
