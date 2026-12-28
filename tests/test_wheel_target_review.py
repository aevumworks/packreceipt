import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from examples.wheel_tag_replay import write_variant
from packreceipt.wheel_target_review import review


class WheelTargetReview(unittest.TestCase):
    def test_payload_and_roster_are_independent(self):
        with tempfile.TemporaryDirectory() as d:
            base=Path(d).resolve()
            wheel=base/"fixture-1.0-py3-none-any.whl"
            record="fixture-1.0.dist-info/RECORD"
            files={"fixture/__init__.py":b"VALUE = 1\n",
                   "fixture-1.0.dist-info/METADATA":b"Metadata-Version: 2.1\nName: fixture\nVersion: 1.0\n",
                   "fixture-1.0.dist-info/WHEEL":b"Wheel-Version: 1.0\nRoot-Is-Purelib: true\nTag: py3-none-any\n",
                   record:b""}
            write_variant(wheel,files,record)
            pin=hashlib.sha256(wheel.read_bytes()).hexdigest()
            root=base/"target";root.mkdir()
            for name,data in files.items():
                dst=root/name;dst.parent.mkdir(exist_ok=True);dst.write_bytes(data)
            # Installation has a rewritten RECORD and unrelated metadata: neither
            # changes the selected package payload and same-name roster.
            (root/record).write_bytes(b"installed record")
            unrelated=root/"another-1.0.dist-info";unrelated.mkdir()
            (unrelated/"METADATA").write_bytes(b"unrelated")
            self.assertTrue(review(wheel,pin,root)["matched"])
            old=root/"fixture-0.9.dist-info";old.mkdir()
            (old/"METADATA").write_bytes(b"Name: fixture\nVersion: 0.9\n")
            mismatch=review(wheel,pin,root)
            self.assertFalse(mismatch["matched"]);self.assertEqual(mismatch["issues"],[])
            (root/"fixture/__init__.py").write_bytes(b"VALUE = 2\n")
            mismatch=review(wheel,pin,root)
            self.assertEqual(mismatch["issues"],[{"group":"payload","path":"fixture/__init__.py","status":"wrong_bytes"}])
            (root/"fixture/__init__.py").unlink()
            self.assertEqual(review(wheel,pin,root)["issues"][0]["status"],"missing")
            self.assertEqual(hashlib.sha256(wheel.read_bytes()).hexdigest(),pin)
            args=[sys.executable,"-S","-B","-m","packreceipt","wheel-target-review",str(wheel),str(root),"--require-approved-sha256"]
            proc=subprocess.run(args+[pin],capture_output=True)
            self.assertEqual(proc.returncode,1,proc.stderr)
            self.assertFalse(json.loads(proc.stdout)["matched"])
            proc=subprocess.run(args+["0"*64],capture_output=True)
            self.assertEqual(proc.returncode,2,proc.stderr)
