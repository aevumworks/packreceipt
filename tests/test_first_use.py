"""Check the documented installation-free trial against real CLI subprocesses."""
import ast
import contextlib
import io
import json
import os
import re
import sqlite3
from pathlib import Path
import subprocess
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]


class FirstUse(unittest.TestCase):
    def test_bilingual_first_run_points_to_same_pinned_source(self):
        pattern = r"https://github\.com/aevumworks/packreceipt/archive/([a-f0-9]{40})\.zip"
        pins = []
        for name in ("README.md","README.zh-CN.md"):
            body = (ROOT/name).read_text(encoding="utf-8")
            commands = re.findall(r"(?m)^python [^\n]+", body)
            self.assertEqual(commands[0],"python -S -B -m examples.try_receipts")
            introductory = body[:body.index(commands[0])]
            match = re.search(pattern,introductory)
            self.assertIsNotNone(match)
            self.assertIn("--force",introductory)  # keep old release warning visible
            self.assertIn("v0.1.0",introductory)
            pins.append(match.group(1))
        self.assertEqual(pins[0],pins[1])

    def test_landing_references_and_local_links_survive(self):
        declared = set((ROOT/"RELEASE-FILES.txt").read_text(encoding="utf-8").splitlines())
        for landing, reference in (("README.md", "REFERENCE.md"), ("README.zh-CN.md", "REFERENCE.zh-CN.md")):
            body = (ROOT/landing).read_text(encoding="utf-8")
            self.assertIn(f"]({reference})", body)
            self.assertIn(reference, declared)
            self.assertLess(len(body.splitlines()), 120)
            for name in (landing, reference):
                for target in re.findall(r"\]\(([^)\s]+)\)", (ROOT/name).read_text(encoding="utf-8")):
                    if target.startswith(("http://", "https://", "#", "mailto:")):
                        continue
                    self.assertTrue((ROOT/target.split("#")[0]).is_file(), (name, target))

    def test_grouped_help_preserves_every_registered_command(self):
        from packreceipt.__main__ import command_guide, main
        tree=ast.parse((ROOT/"packreceipt"/"__main__.py").read_text(encoding="utf-8"))
        names={node.args[0].value for node in ast.walk(tree)
               if isinstance(node,ast.Call) and isinstance(node.func,ast.Name)
               and node.func.id=="add_command" and node.args and isinstance(node.args[0],ast.Constant)}
        def help_text(args):
            with contextlib.redirect_stdout(io.StringIO()) as stdout:
                with self.assertRaises(SystemExit) as error:main(args)
            self.assertEqual(error.exception.code,0)
            return stdout.getvalue()
        root=help_text(["--help"])
        rows=re.findall(r"(?m)^  ([a-z][a-z0-9-]+)  [A-Z]",root)
        self.assertGreaterEqual(len(names),6)
        self.assertEqual(set(rows),names)
        self.assertEqual(len(rows),len(names))
        self.assertIn("Folder deliveries:",root)
        self.assertIn("python -m packreceipt demo",root)
        self.assertLess(root.index("Folder deliveries:"),root.index("Python packages and environments:"))
        self.assertIn("future-check",command_guide({"future-check":"New registered command."}))
        for name in names:
            self.assertIn("--help",help_text([name,"--help"]))

    def test_grouped_help_respects_narrow_terminal(self):
        tree=ast.parse((ROOT/"packreceipt"/"__main__.py").read_text(encoding="utf-8"))
        expected={node.args[0].value for node in ast.walk(tree)
                  if isinstance(node,ast.Call) and isinstance(node.func,ast.Name)
                  and node.func.id=="add_command" and node.args and isinstance(node.args[0],ast.Constant)}
        previous=None
        for width in (40, 48, 60, 80, 100, 120):
            with self.subTest(width=width):
                env={**os.environ,"COLUMNS":str(width)}
                result=subprocess.run([sys.executable,"-S","-B","-m","packreceipt","--help"],
                                      cwd=ROOT,env=env,capture_output=True,check=True,text=True,timeout=20)
                body=result.stdout
                self.assertTrue(all(len(line)<=width for line in body.splitlines()))
                guide=body[body.index("Folder deliveries:"):]
                rows=re.findall(r"(?m)^  ([a-z][a-z0-9-]+)(?:  |$)",guide)
                self.assertEqual(set(rows),expected)
                self.assertEqual(len(rows),len(expected))
                self.assertIn("  python -m packreceipt demo\n",body)
                self.assertIn("  python -m packreceipt COMMAND --help\n",body)
                words=guide.split()
                if previous is not None:self.assertEqual(words,previous)
                previous=words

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
