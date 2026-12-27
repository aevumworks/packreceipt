"""Transport bounds: never read non-exact range responses."""
import hashlib
import importlib.util
from pathlib import Path
from tempfile import TemporaryDirectory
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


    @unittest.skipUnless(importlib.util.find_spec("safetensors") and importlib.util.find_spec("numpy"),
                         "optional native safetensors dependencies")
    def test_actual_native_loader_rejects_shape_dtype_span_mismatch(self):
        import numpy as np
        from safetensors import safe_open, SafetensorError
        from safetensors.numpy import save_file
        with TemporaryDirectory() as td:
            path=Path(td)/"x.safetensors"
            save_file({"a":np.arange(6,dtype=np.float32).reshape(2,3),
                       "scalar":np.array(5,dtype=np.int16),
                       "empty":np.zeros((0,4),dtype=np.float16)},str(path))
            original=path.read_bytes()
            n=int.from_bytes(original[:8],"little")
            index=json.dumps({"metadata":{"total_size":len(original)-8-n},
                "weight_map":{key:"x.safetensors" for key in ("a","scalar","empty")}}).encode()
            for mode in ("original","shape","dtype"):
                obj=json.loads(original[8:8+n])
                if mode=="shape":obj["a"]["shape"]=[2,4]
                if mode=="dtype":obj["a"]["dtype"]="F64"
                header=json.dumps(obj,separators=(",",":")).encode()
                self.assertLessEqual(len(header),n)
                data=original[:8]+header.ljust(n,b" ")+original[8+n:]
                self.assertEqual(len(data),len(original))
                self.assertEqual(data[8+n:],original[8+n:])
                path.write_bytes(data)
                def ranged(root,name,start,end):
                    self.assertEqual(name,"x.safetensors")
                    self.assertLessEqual(end,7+n)
                    return data[start:end+1],len(data)
                with patch.object(audit.urllib.request,"urlopen",return_value=self.response(200,{},index)), \
                     patch.object(audit,"ranged",side_effect=ranged) as calls:
                    old=audit.review("example/model","a"*40,hashlib.sha256(index).hexdigest())
                    self.assertTrue(old["all_rosters_match"] and old["index_total_size_matches"])
                    self.assertEqual(calls.call_count,2)
                    if mode=="original":
                        with safe_open(str(path),framework="np") as f:
                            self.assertEqual(set(f.keys()),{"a","scalar","empty"})
                        strict=audit.review("example/model","a"*40,hashlib.sha256(index).hexdigest(),
                                            require_tensor_span_schema=True)
                        self.assertTrue(strict["tensor_span_schema_verified"])
                    else:
                        with self.assertRaises(SafetensorError):
                            with safe_open(str(path),framework="np"):pass
                        with self.assertRaisesRegex(ValueError,"shape and dtype"):
                            audit.review("example/model","a"*40,hashlib.sha256(index).hexdigest(),
                                         require_tensor_span_schema=True)
                self.assertEqual(path.read_bytes(),data)

    def test_scoped_spans_reject_unsupported_and_invalid_declarations(self):
        for field in ({"dtype":"F8_E4M3","shape":[4]}, {"dtype":"F32","shape":[True]},
                      {"dtype":"F32","shape":[-1]}, {"dtype":"F32","shape":[1]*65},
                      {"dtype":"F32","shape":[2**63]}, {"dtype":"F32","shape":"1"}):
            with self.subTest(field=field),self.assertRaises(ValueError):
                audit.validate_tensor_span(field,0,4)
        for dtype,shape,length in (("BF16",[2,3],12),("I16",[],2),("F32",[0,5],0)):
            audit.validate_tensor_span({"dtype":dtype,"shape":shape},0,length)

if __name__=="__main__":
    unittest.main()
