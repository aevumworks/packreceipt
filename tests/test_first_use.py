"""Check the documented installation-free trial against real CLI subprocesses."""
import json
import sqlite3
from pathlib import Path
import subprocess
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]


class FirstUse(unittest.TestCase):
    def test_all_supported_receipts_without_site_packages(self):
        result=subprocess.run([sys.executable,"-S","-B","-m","examples.try_receipts"],
                              cwd=ROOT,check=True,capture_output=True,timeout=120)
        data=json.loads(result.stdout)
        self.assertTrue(data["trial_ok"])
        expected={"folder":[0,1,1],"wheel":[0,1,0,1],"npm":[0,1],"glb":[0,1],"morph_pose":[0,1,0]}
        if sqlite3.sqlite_version_info >= (3,37,0):
            expected["sqlite_fk"]=[0,1,1]
            self.assertTrue(data["all_receipts_exercised"])
            self.assertEqual(data["skipped"],{})
            self.assertEqual(data["receipts"]["sqlite_fk"][1]["violations"],1)
            self.assertTrue(data["receipts"]["sqlite_fk"][1]["integrity_ok"])
            self.assertFalse(data["receipts"]["sqlite_fk"][2]["declarations_match"])
        else:
            self.assertFalse(data["all_receipts_exercised"])
            self.assertEqual(set(data["skipped"]),{"sqlite_fk"})
        self.assertEqual(data["verdict_count"],sum(map(len,expected.values())))
        self.assertEqual({k:[row["exit"] for row in v] for k,v in data["receipts"].items()},expected)
        self.assertTrue(data["receipts"]["wheel"][1]["record_matches"])
        self.assertFalse(data["receipts"]["wheel"][1]["compatibility_matches"])
        self.assertTrue(data["receipts"]["wheel"][2]["dependency_contract_matches"])
        self.assertTrue(data["receipts"]["wheel"][3]["record_matches"])
        self.assertTrue(data["receipts"]["wheel"][3]["compatibility_matches"])
        self.assertFalse(data["receipts"]["wheel"][3]["dependency_contract_matches"])
        self.assertTrue(data["receipts"]["npm"][1]["target_present"])
        self.assertFalse(data["receipts"]["npm"][1]["binding_matches"])
        self.assertTrue(data["receipts"]["glb"][1]["bounds_match"])
        self.assertFalse(data["receipts"]["glb"][1]["sequence_matches"])
        self.assertTrue(data["receipts"]["morph_pose"][1]["bin_matches"])
        self.assertFalse(data["receipts"]["morph_pose"][1]["pose_matches"])
        self.assertFalse(data["receipts"]["morph_pose"][2]["bin_matches"])
        self.assertTrue(data["receipts"]["morph_pose"][2]["pose_matches"])

    def test_old_sqlite_capability_is_not_reported_as_executed(self):
        from examples import try_receipts
        from unittest.mock import patch
        # The capability branch is simulated; the other 14 CLI verdicts
        # still execute against real subprocesses.
        with patch.object(try_receipts.sqlite3,"sqlite_version_info",(3,36,0)):
            data=try_receipts.trial()
        self.assertTrue(data["trial_ok"])
        self.assertFalse(data["all_receipts_exercised"])
        self.assertEqual(data["verdict_count"],14)
        self.assertNotIn("sqlite_fk",data["receipts"])
        self.assertEqual(set(data["skipped"]),{"sqlite_fk"})
