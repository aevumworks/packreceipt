import json
from pathlib import Path
import subprocess
import sys
import unittest

class Quickstart(unittest.TestCase):
    def test_no_site_trial(self):
        root=Path(__file__).resolve().parents[1]
        p=subprocess.run([sys.executable,"-S","-B","-m","examples.try_wheel_ownership"],cwd=root,capture_output=True,timeout=60)
        self.assertEqual(p.returncode,0,p.stderr)
        self.assertEqual(json.loads(p.stdout),json.loads((root/"examples/try-wheel-ownership-observed.json").read_text()))
