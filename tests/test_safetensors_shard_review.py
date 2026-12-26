import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from examples.safetensors_shard_review import expected,review


class IndexTest(unittest.TestCase):
    def test_ambiguous_and_unsafe_index_fails(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/"index.json"
            for data in ['{"weight_map":{"a":"x.safetensors","a":"y.safetensors"}}',
                         '{"weight_map":{"a":"../x.safetensors"}}',
                         '{"weight_map":{"a":"x.safetensors","b":"X.safetensors"}}']:
                p.write_text(data)
                with self.assertRaises(ValueError):
                    expected(p)


@unittest.skipUnless(importlib.util.find_spec("numpy") and importlib.util.find_spec("safetensors"),
                     "optional numpy and safetensors required")
class ShardTest(unittest.TestCase):
    def test_native_wrong_membership_despite_equal_sizes_and_global_roster(self):
        import numpy as np
        from safetensors.numpy import save_file,load_file
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);idx=root/"index.json";stage=root/"received";stage.mkdir()
            files=["model-00001-of-00002.safetensors","model-00002-of-00002.safetensors"]
            idx.write_text(json.dumps({"weight_map":{"layer.a":files[0],"layer.b":files[1]}}))
            arrays={k:np.arange(4,dtype=np.float32) for k in ("layer.a","layer.b")}
            def write(order):
                for name,k in zip(files,order):
                    save_file({k:arrays[k]},str(stage/name))
            write(("layer.a","layer.b"))
            sizes=[(stage/f).stat().st_size for f in files]
            self.assertTrue(review(idx,stage)["matches"])
            write(("layer.b","layer.a"))
            self.assertEqual(sizes,[(stage/f).stat().st_size for f in files])
            self.assertEqual(set().union(*(set(load_file(str(stage/f))) for f in files)),set(arrays))
            report=review(idx,stage)
            self.assertFalse(report["matches"])
            self.assertEqual(len(report["changed_shards"]),2)
            proc=subprocess.run([sys.executable,"examples/safetensors_shard_review.py",str(idx),str(stage)],capture_output=True)
            self.assertEqual(proc.returncode,1,proc.stderr)
            self.assertEqual(json.loads(proc.stdout),report)
            (stage/files[0]).unlink()
            self.assertEqual(review(idx,stage)["missing_shards"],[files[0]])
            save_file({"layer.a":arrays["layer.a"]},str(stage/"unexpected.safetensors"))
            self.assertEqual(review(idx,stage)["extra_shards"],["unexpected.safetensors"])


if __name__=="__main__":
    unittest.main()
