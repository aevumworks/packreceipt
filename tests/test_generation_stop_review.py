import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from packreceipt.generation_stop_review import review,stop_index,eos_ids,read_config
from types import SimpleNamespace
from unittest.mock import patch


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
                return subprocess.run([sys.executable,"-S","-B","-m","packreceipt","generation-stop-review",
                    str(a),str(b),"--require-approved-sha256",p],capture_output=True)
            b.write_bytes(b'{"eos_token_id":2}')
            self.assertEqual(run(pin).returncode,1)
            b.write_bytes(a.read_bytes())
            self.assertEqual(run(pin).returncode,0)
            self.assertEqual(run("0"*64).returncode,2)
            b.write_bytes(b'{"eos_token_id":2,"eos_token_id":4}')
            self.assertEqual(run(pin).returncode,2)
            b.write_bytes(b'{"eos_token_id":2,"temperature":NaN}')
            self.assertEqual(run(pin).returncode,2)
            b.unlink();b.mkdir()
            self.assertEqual(run(pin).returncode,2)


    def test_cross_api_ctime_is_not_a_mutation(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"config.json"
            raw=b'{"eos_token_id":2}';path.write_bytes(raw)
            info=path.lstat()
            fields={k:getattr(info,k) for k in
                    ("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns")}
            # Windows lstat/fstat can disagree on ctime while the observed
            # file handle and path are both stable. Only change that field.
            opened=SimpleNamespace(**(fields|{"st_ctime_ns":fields["st_ctime_ns"]+1}))
            with patch("packreceipt.generation_stop_review.os.fstat",side_effect=[opened,opened]):
                config,pin=read_config(path)
            self.assertEqual(config,{"eos_token_id":2})
            self.assertEqual(pin,hashlib.sha256(raw).hexdigest())

            changed=SimpleNamespace(**(fields|{"st_ctime_ns":fields["st_ctime_ns"]+2}))
            with patch("packreceipt.generation_stop_review.os.fstat",side_effect=[opened,changed]):
                with self.assertRaisesRegex(ValueError,"changed during"):
                    read_config(path)
            wrong_identity=SimpleNamespace(**(fields|{"st_ino":fields["st_ino"]+1}))
            with patch("packreceipt.generation_stop_review.os.fstat",return_value=wrong_identity):
                with self.assertRaisesRegex(ValueError,"changed before"):
                    read_config(path)

    def test_portable_command_matches_source(self):
        from packreceipt import __version__
        repo=Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);dist=root/"dist"
            subprocess.run([sys.executable,str(repo/"scripts/build_release.py"),"--out-dir",str(dist)],check=True,capture_output=True)
            a=root/"approved.json";b=root/"candidate.json"
            a.write_bytes(b'{"eos_token_id":[2,4]}')
            pin=hashlib.sha256(a.read_bytes()).hexdigest()
            for data,expected in ((b'{"eos_token_id":[4,2]}',0),(b'{"eos_token_id":2}',1),(b'{}',2)):
                b.write_bytes(data)
                args=["generation-stop-review",str(a),str(b),"--require-approved-sha256",pin]
                source=subprocess.run([sys.executable,"-S","-B","-m","packreceipt",*args],cwd=repo,capture_output=True)
                portable=subprocess.run([sys.executable,"-I","-S","-B",str(dist/f"packreceipt-{__version__}.pyz"),*args],cwd=root,capture_output=True)
                self.assertEqual((source.returncode,source.stdout),(portable.returncode,portable.stdout))
                self.assertEqual(source.returncode,expected)
