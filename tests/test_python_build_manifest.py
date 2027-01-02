import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from packreceipt.python_build_manifest import review,selected_name,exit_code,review_path

URL="https://releases.astral.sh/github/python-build-standalone/releases/download/20261211/cpython-3.12.16%2B20261211-x86_64-unknown-linux-gnu-install_only_stripped.tar.gz"
TAG,NAME=selected_name(URL)
PAYLOAD=b"trusted fictional archive bytes, not a Python interpreter"
DIGEST=hashlib.sha256(PAYLOAD).hexdigest()
MANIFEST=(DIGEST+"  "+NAME+"\n").encode()
PIN=hashlib.sha256(MANIFEST).hexdigest()

class PythonBuildManifestTests(unittest.TestCase):
    def test_binding(self):
        self.assertEqual(review(URL,TAG,MANIFEST,PIN)["declared_sha256"],DIGEST)
        self.assertEqual(exit_code(review(URL,TAG,(DIGEST+"  other.tar.gz\n").encode(),hashlib.sha256((DIGEST+"  other.tar.gz\n").encode()).hexdigest())),1)
        for bad in [URL.replace("20261211/cpython","20261215/cpython"),URL+"?x=1",URL.replace("releases.astral.sh","example.com")]:
            with self.assertRaises(ValueError):selected_name(bad)
        with self.assertRaises(ValueError):review(URL,"20261215",MANIFEST,PIN)
        with self.assertRaises(ValueError):review(URL,TAG,MANIFEST,"0"*64)
        dup=MANIFEST*2
        with self.assertRaises(ValueError):review(URL,TAG,dup,hashlib.sha256(dup).hexdigest())

    def test_cli_and_bytes(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);selection=p/"selection.json";mf=p/"manifest";archive=p/"bytes"
            selection.write_text(json.dumps({"status":"selected","selected":{"url":URL}}))
            spin=hashlib.sha256(selection.read_bytes()).hexdigest()
            mf.write_bytes(MANIFEST);archive.write_bytes(PAYLOAD)
            args=[sys.executable,"-S","-B","-m","packreceipt","python-build-manifest",str(selection),str(mf),"--manifest-tag",TAG,"--require-manifest-sha256",PIN,"--require-selection-sha256",spin]
            for payload,expected in ((PAYLOAD,0),(PAYLOAD+b"!",1)):
                archive.write_bytes(payload);before=selection.read_bytes(),mf.read_bytes(),archive.read_bytes()
                r=subprocess.run(args+["--archive",str(archive)],cwd=Path(__file__).resolve().parents[1],capture_output=True,text=True)
                self.assertEqual(r.returncode,expected)
                self.assertEqual(json.loads(r.stdout),review_path(selection,mf,TAG,PIN,spin,archive))
                self.assertEqual(before,(selection.read_bytes(),mf.read_bytes(),archive.read_bytes()))
            bad=subprocess.run(args[:-1]+["0"*64],cwd=Path(__file__).resolve().parents[1],capture_output=True,text=True)
            self.assertEqual(bad.returncode,2)
