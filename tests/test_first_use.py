"""Check the documented installation-free trial against real CLI subprocesses."""
import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]


class FirstUse(unittest.TestCase):
    def test_all_four_receipts_without_site_packages(self):
        result=subprocess.run([sys.executable,"-S","-B","-m","examples.try_receipts"],
                              cwd=ROOT,check=True,capture_output=True,timeout=120)
        data=json.loads(result.stdout)
        self.assertTrue(data["trial_ok"])
        expected={"folder":[0,1,1],"wheel":[0,1],"npm":[0,1],"glb":[0,1]}
        self.assertEqual({k:[row["exit"] for row in v] for k,v in data["receipts"].items()},expected)
        self.assertTrue(data["receipts"]["wheel"][1]["record_matches"])
        self.assertFalse(data["receipts"]["wheel"][1]["compatibility_matches"])
        self.assertTrue(data["receipts"]["npm"][1]["target_present"])
        self.assertFalse(data["receipts"]["npm"][1]["binding_matches"])
        self.assertTrue(data["receipts"]["glb"][1]["bounds_match"])
        self.assertFalse(data["receipts"]["glb"][1]["sequence_matches"])
