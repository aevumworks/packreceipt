"""Source, zipapp and installed wheel compare the same pinned chat receipts."""
import hashlib
import importlib.metadata
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from packreceipt import __version__

ROOT = Path(__file__).resolve().parents[1]


class PackagedChatTokenReview(unittest.TestCase):
    def test_three_distributions(self):
        try:
            if int(importlib.metadata.version("setuptools").split(".")[0]) < 77:
                self.skipTest("requires setuptools>=77")
            importlib.metadata.version("wheel")
        except importlib.metadata.PackageNotFoundError:
            self.skipTest("optional native build dependencies")
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            dist, wheels = base/"dist", base/"wheels"
            wheels.mkdir()
            subprocess.run([sys.executable, "scripts/build_release.py", "--out-dir", str(dist)],
                           cwd=ROOT, check=True, capture_output=True, timeout=120)
            subprocess.run([sys.executable, "scripts/build_wheel.py", "--out-dir", str(wheels)],
                           cwd=ROOT, check=True, capture_output=True, timeout=120)
            wheel, = wheels.glob("*.whl")
            installed = base/"installed"
            subprocess.run([sys.executable, "-m", "pip", "install", "--no-index", "--no-deps",
                            "--target", str(installed), str(wheel)], cwd=base, check=True,
                           capture_output=True, timeout=120)
            prefixes = [
                ([sys.executable, "-S", "-B", "-m", "packreceipt"], ROOT),
                ([sys.executable, "-I", "-S", "-B", str(dist/f"packreceipt-{__version__}.pyz")], base),
                ([sys.executable, "-I", "-S", "-B", "-c",
                  "import sys; sys.path.insert(0,sys.argv.pop(1)); from packreceipt.__main__ import main; raise SystemExit(main())",
                  str(installed)], base),
            ]
            fixture = {"schema": "packreceipt.chat-token.v1", "cases": [
                {"id": "fixture", "case_sha256": "1"*64, "rendered_sha256": "2"*64,
                 "token_ids_sha256": "3"*64, "token_count": 9}]}
            raw = json.dumps(fixture).encode()
            approved, observed = base/"approved.json", base/"received.json"
            approved.write_bytes(raw)
            pin = hashlib.sha256(raw).hexdigest()
            changed = raw.replace(b"3"*64, b"4"*64)
            for body, h, expected in [(raw,pin,0),(changed,pin,1),(raw,"0"*64,2),
                                      (b'{"schema":"x","schema":"y"}',pin,2),
                                      (raw.replace(b'9}',b'NaN}'),pin,2),
                                      (b"{}",pin,2)]:
                observed.write_bytes(body)
                results = []
                for prefix, cwd in prefixes:
                    proc = subprocess.run(prefix+["chat-token-review",str(approved),str(observed),
                            "--require-approved-sha256",h],cwd=cwd,capture_output=True,timeout=30)
                    self.assertEqual(proc.returncode,expected,proc.stderr)
                    results.append((proc.stdout,proc.stderr))
                self.assertEqual(results[0],results[1])
                self.assertEqual(results[0],results[2])
                self.assertEqual(approved.read_bytes(),raw)
                self.assertEqual(observed.read_bytes(),body)
            print("chat-token-review: 18 exact source/zipapp/installed controls")

            # Reuse the exact same built artifacts for padded-token receipts.
            from packreceipt.padded_token_review import observe
            fixture=observe([{"id":"a","input_ids":[0,0,2],"attention_mask":[0,1,1]},
                             {"id":"b","input_ids":[1,2,3],"attention_mask":[1,1,1]}])
            raw=json.dumps(fixture).encode()
            approved.write_bytes(raw);pin=hashlib.sha256(raw).hexdigest()
            wrong=json.dumps(observe([{"id":"a","input_ids":[0,0,2],"attention_mask":[0,0,1]},
                                     {"id":"b","input_ids":[1,2,3],"attention_mask":[1,1,1]}])).encode()
            reorder=json.dumps(dict(fixture,rows=list(reversed(fixture["rows"])))).encode()
            for body,h,expected in [(raw,pin,0),(wrong,pin,1),(reorder,pin,1),(raw,"0"*64,2),
                                    (b'{"schema":"x","schema":"y"}',pin,2),(b"{}",pin,2)]:
                observed.write_bytes(body);results=[]
                for prefix,cwd in prefixes:
                    proc=subprocess.run(prefix+["padded-token-review",str(approved),str(observed),"--require-approved-sha256",h],
                                        cwd=cwd,capture_output=True,timeout=30)
                    self.assertEqual(proc.returncode,expected,proc.stderr);results.append((proc.stdout,proc.stderr))
                self.assertEqual(results[0],results[1]);self.assertEqual(results[0],results[2])
                self.assertEqual(approved.read_bytes(),raw);self.assertEqual(observed.read_bytes(),body)
            print("padded-token-review: 18 exact source/zipapp/installed controls")

            capture=base/"capture.json"
            approved_rows=[{"id":"a","input_ids":[151643,0,151643],"attention_mask":[0,1,1]},
                           {"id":"b","input_ids":[1,2,3],"attention_mask":[1,1,1]}]
            wrong_rows=[dict(approved_rows[0],attention_mask=[0,1,0]),approved_rows[1]]
            raw=json.dumps({"schema":"packreceipt.padded-token-capture.v1","rows":approved_rows}).encode()
            wrong=json.dumps({"schema":"packreceipt.padded-token-capture.v1","rows":wrong_rows}).encode()
            for body,h,expected,rows in [(raw,hashlib.sha256(raw).hexdigest(),0,approved_rows),
                                         (wrong,hashlib.sha256(wrong).hexdigest(),0,wrong_rows),
                                         (raw,"0"*64,2,None),(b'{"schema":"x","schema":"y"}',None,2,None)]:
                capture.write_bytes(body)
                results=[]
                for prefix,cwd in prefixes:
                    cmd=prefix+["padded-token-capture",str(capture)]
                    if h is not None:cmd+=["--require-input-sha256",h]
                    proc=subprocess.run(cmd,cwd=cwd,capture_output=True,timeout=30)
                    self.assertEqual(proc.returncode,expected,proc.stderr)
                    if rows is not None:self.assertEqual(json.loads(proc.stdout),observe(rows))
                    results.append((proc.stdout,proc.stderr))
                self.assertEqual(results[0],results[1]);self.assertEqual(results[0],results[2])
                self.assertEqual(capture.read_bytes(),body)
            print("padded-token-capture: 12 exact source/zipapp/installed controls")

            rows=[{"source_id":"a","window":0,"input_ids":[1,2],"offset_mapping":[[0,1],[2,3]]},
                  {"source_id":"b","window":0,"input_ids":[1,2],"offset_mapping":[[0,1],[2,3]]}]
            raw=json.dumps(rows).encode()
            approved.write_bytes(raw);pin=hashlib.sha256(raw).hexdigest()
            swapped=json.dumps([{**r,"source_id":name} for r,name in zip(rows,("b","a"))]).encode()
            shifted=json.dumps([{**rows[0],"offset_mapping":[[1,2],[3,4]]},rows[1]]).encode()
            for body,h,expected in ((raw,pin,0),(swapped,pin,1),(shifted,pin,1),
                                    (raw,"0"*64,2),(b"{}",pin,2)):
                observed.write_bytes(body);results=[]
                for prefix,cwd in prefixes:
                    proc=subprocess.run(prefix+["overflow-window-review",str(approved),str(observed),
                                      "--require-approved-sha256",h],cwd=cwd,capture_output=True,timeout=30)
                    self.assertEqual(proc.returncode,expected,proc.stderr);results.append((proc.stdout,proc.stderr))
                self.assertEqual(results[0],results[1]);self.assertEqual(results[0],results[2])
                self.assertEqual(approved.read_bytes(),raw);self.assertEqual(observed.read_bytes(),body)
            print("overflow-window-review: 15 exact source/zipapp/installed controls")
