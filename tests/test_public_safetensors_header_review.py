"""Transport bounds: never read non-exact range responses."""
import hashlib
import json
import unittest
from unittest.mock import patch, Mock
from examples import public_safetensors_header_review as audit


class HeaderReviewTest(unittest.TestCase):
    def response(self,status,headers,body):
        result=Mock()
        result.status=status;result.headers=headers;result.read.return_value=body
        result.__enter__=Mock(return_value=result)
        result.__exit__=Mock(return_value=False)
        return result

    def test_ignored_or_inconsistent_range_never_reads_body(self):
        valid={"Content-Range":"bytes 0-7/100","Content-Length":"8"}
        cases=[(200,valid),(206,{}),(206,{**valid,"Content-Range":"bytes 1-8/100"}),
               (206,{**valid,"Content-Length":"100"}),(206,{**valid,"Content-Encoding":"gzip"}),
               (206,{**valid,"Content-Range":"bytes 0-7/7"})]
        for status,headers in cases:
            with self.subTest(status=status,headers=headers):
                response=self.response(status,headers,b"bad data")
                with patch.object(audit.urllib.request,"urlopen",return_value=response):
                    with self.assertRaises(ValueError):
                        audit.ranged("https://huggingface.co/example/model/resolve/"+"a"*40+"/",
                                     "model.safetensors",0,7)
                    response.read.assert_not_called()

    def test_exact_and_short_range(self):
        headers={"Content-Range":"bytes 0-7/100","Content-Length":"8"}
        for body in (b"12345678",b"1234567",b"123456789"):
            response=self.response(206,headers,body)
            with patch.object(audit.urllib.request,"urlopen",return_value=response):
                if len(body)==8:
                    self.assertEqual(audit.ranged("https://huggingface.co/","model.safetensors",0,7),(body,100))
                else:
                    with self.assertRaises(ValueError):
                        audit.ranged("https://huggingface.co/","model.safetensors",0,7)
                response.read.assert_called_once_with(9)

    def test_pin_and_flat_name_fail_before_shard_requests(self):
        for index,pin in [
            ({"metadata":{"total_size":1},"weight_map":{"a":"x.safetensors"}},"0"*64),
            ({"metadata":{"total_size":1},"weight_map":{"a":"../x.safetensors"}},None),
            ({"metadata":{"total_size":1},"weight_map":{"a":"x.safetensors","b":"X.safetensors"}},None),
        ]:
            raw=json.dumps(index).encode()
            response=self.response(200,{},raw)
            with patch.object(audit.urllib.request,"urlopen",return_value=response) as request:
                with self.assertRaises(ValueError):
                    audit.review("example/model","a"*40,pin or hashlib.sha256(raw).hexdigest())
                self.assertEqual(request.call_count,1)

    def test_aggregate_metadata_budget_before_header_read(self):
        raw=json.dumps({"metadata":{"total_size":8},"weight_map":{"a":"x.safetensors"}}).encode()
        response=self.response(200,{},raw)
        with patch.object(audit.urllib.request,"urlopen",return_value=response), \
             patch.object(audit,"MAX_TOTAL_METADATA",len(raw)+8), \
             patch.object(audit,"ranged",return_value=((32).to_bytes(8,"little"),48)) as ranged:
            with self.assertRaises(ValueError):
                audit.review("example/model","a"*40,hashlib.sha256(raw).hexdigest())
            self.assertEqual(ranged.call_count,1)

if __name__=="__main__":
    unittest.main()
