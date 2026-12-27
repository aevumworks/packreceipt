import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from scripts.wheel_tag_review import expand,filename_tags,metadata_tags,review
from examples.wheel_tag_replay import write_variant


class WheelTagTests(unittest.TestCase):
    def test_expanded_tag_sets_and_pure_policy(self):
        self.assertEqual(expand("py2.py3-none-any"),{"py2-none-any","py3-none-any"})
        self.assertEqual(filename_tags("fixture-1.0-py2.py3-none-any.whl"),
                         {"py2-none-any","py3-none-any"})
        self.assertEqual(metadata_tags(b"Wheel-Version: 1.0\nRoot-Is-Purelib: true\nTag: py2-none-any\nTag: py3-none-any\n"),
                         ({"py2-none-any","py3-none-any"},True))
        for value in ("py3-none","py3.py3-none-any","py3--any","py3-none-ANY","py3-none-any/x"):
            with self.assertRaises(ValueError):expand(value)
        for value in (b"Root-Is-Purelib: true\nTag: py3-none-any\nTag: py3-none-any\n",
                      b"Root-Is-Purelib: true\nRoot-Is-Purelib: false\nTag: py3-none-any\n",
                      b"Tag: py3-none-any\n"):
            with self.assertRaises(ValueError):metadata_tags(value)
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);p=root/"fixture-1.0-py3-none-any.whl";member="fixture-1.0.dist-info/WHEEL";record="fixture-1.0.dist-info/RECORD"
            for pure in ("true","false"):
                value=f"Wheel-Version: 1.0\nRoot-Is-Purelib: {pure}\nTag: py3-none-any\n".encode()
                write_variant(p,{member:value,record:b""},record)
                self.assertTrue(review(p)["matched"])
                self.assertEqual(review(p,True)["matched"],pure=="true")
            proc=subprocess.run([sys.executable,"-m","scripts.wheel_tag_review",str(p),"--require-universal"],
                                capture_output=True)
            self.assertEqual(proc.returncode,1)
            self.assertTrue(json.loads(proc.stdout)["tag_sets_match"])

    @unittest.skipUnless(importlib.util.find_spec("setuptools") and importlib.util.find_spec("wheel"),
                         "optional native packaging tools")
    def test_native_pip_filename_metadata_agreement(self):
        from examples.wheel_tag_replay import replay
        rows=replay()
        self.assertEqual([r["variant"] for r in rows],["approved","wrong_internal","nonpure_flag","wrong_filename"])
        self.assertEqual([r["install_exit"] for r in rows],[0,0,0,1])
        self.assertEqual([r["runtime_output"] for r in rows],["APPROVED","APPROVED","APPROVED",None])
        self.assertTrue(all(r["receipt"]["record_matches"] for r in rows))
        self.assertEqual([r["receipt"]["tag_sets_match"] for r in rows],[True,False,True,False])
        self.assertEqual([r["receipt"]["matched"] for r in rows],[True,False,False,False])
