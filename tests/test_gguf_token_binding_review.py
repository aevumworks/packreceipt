import hashlib
import struct
import unittest
from examples.gguf_token_binding_review import extract
from examples.public_gguf_header_replay import tensor


def ss(raw):
    return struct.pack("<Q",len(raw))+raw


def item(name,kind,value):
    return ss(name.encode())+struct.pack("<I",kind)+value


def fixture(role=1,type_count=2):
    meta=[item("tokenizer.ggml.tokens",9,struct.pack("<IQ",8,2)+ss(b"x")+ss(b"end")),
          item("tokenizer.ggml.token_type",9,struct.pack("<IQ",5,type_count)+struct.pack("<"+"i"*type_count,*([3]*type_count))),
          item("tokenizer.ggml.eos_token_id",4,struct.pack("<I",role))]
    data=b"GGUF"+struct.pack("<IQQ",3,1,len(meta))+b"".join(meta)+tensor("a",0)
    return data+b"\0"*(-len(data)%32)


class TokenBindingTests(unittest.TestCase):
    def test_exact_selected_and_pin(self):
        data=fixture()
        pin=hashlib.sha256(data).hexdigest()
        result=extract(data,len(data)+16,pin,[1,0])
        self.assertEqual([x["id"] for x in result["tokens"]],[0,1])
        self.assertEqual(result["tokens"][1]["utf8_sha256"],hashlib.sha256(b"end").hexdigest())
        self.assertEqual(result["declared_role_ids"]["tokenizer.ggml.eos_token_id"],1)
        with self.assertRaises(ValueError):extract(data,len(data)+16,"0"*64,[1])
        with self.assertRaises(ValueError):extract(data,len(data)+16,pin,[2])
        with self.assertRaises(ValueError):extract(data,len(data)+16,pin,[1,1])

    def test_bad_role_and_missing_token_types(self):
        for data in (fixture(role=2),fixture(type_count=1)):
            with self.assertRaises(ValueError):extract(data,len(data)+16,hashlib.sha256(data).hexdigest(),[1])
