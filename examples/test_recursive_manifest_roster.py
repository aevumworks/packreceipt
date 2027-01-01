import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from recursive_manifest_roster import review
class ManifestTest(unittest.TestCase):
    def test_native_rosters(self):
        rows=json.loads(Path("recursive-manifest-observed.json").read_text())
        self.assertEqual(len(rows),15)
        for r in rows:
            self.assertTrue(r["matched"] and r["baseline"]["matched_membership"])
            self.assertEqual(r["candidate"]["repeated_occurrences"],0)
            self.assertGreater(r["baseline"]["repeated_occurrences"],0)
        full=[r for r in rows if r["original"]=="**"]
        self.assertEqual([r["baseline"]["repeated_occurrences"] for r in full],[12,36,120,336,660])
    def test_membership_not_multiplicity(self):
        names=["pkg/a/数据.txt","pkg/b.bin"]
        r=review(names,names+names,names[::-1])
        self.assertTrue(r["matched"]);self.assertEqual(r["baseline"]["repeated_occurrences"],2)
        bad=review(names,names,[names[0],"pkg/substitute.bin"])
        self.assertFalse(bad["matched"])
        self.assertEqual(bad["candidate"]["missing"],[names[1]])
        self.assertEqual(bad["candidate"]["unexpected"],["pkg/substitute.bin"])
        with self.assertRaises(ValueError):review(names+names,names,names)
    def test_read_only_cli(self):
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);p=d/"approved.json";q=d/"baseline.json";r=d/"candidate.json"
            names=["pkg/a.txt","pkg/b.bin"]
            p.write_text(json.dumps(names));q.write_text(json.dumps(names+names))
            before=p.read_bytes();pin=hashlib.sha256(before).hexdigest()
            args=[sys.executable,"-S","-B","recursive_manifest_roster.py",str(p),str(q),str(r),"--require-approved-sha256",pin]
            for candidate,status in ((names,0),([names[0]],1)):
                r.write_text(json.dumps(candidate));b=r.read_bytes()
                out=subprocess.run(args,capture_output=True,timeout=10);self.assertEqual(out.returncode,status,out.stderr)
                self.assertEqual(r.read_bytes(),b)
            args[-1]="0"*64
            self.assertEqual(subprocess.run(args,capture_output=True,timeout=10).returncode,2)
            self.assertEqual(p.read_bytes(),before)
