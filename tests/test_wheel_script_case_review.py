import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from examples.wheel_tag_replay import write_variant
from packreceipt.wheel_review import inspect


class ScriptDestinationsTest(unittest.TestCase):
    def test_declared_generated_and_raw_paths(self):
        with TemporaryDirectory() as d:
            p=Path(d)/"fixture-1.0-py3-none-any.whl";root="fixture-1.0.dist-info/";rec=root+"RECORD"
            base={root+"WHEEL":b"Wheel-Version: 1.0\nRoot-Is-Purelib: true\nTag: py3-none-any\n",rec:b""}
            scripts="fixture-1.0.data/scripts/"
            cases=[
                (b"[console_scripts]\ndemo=fixture:main\n",[scripts+"Other"],0),
                (b"[console_scripts]\ndemo=fixture:main\n",[scripts+"Demo"],1),
                (b"[console_scripts]\ndemo=fixture:main\nDemo=fixture:main\n",[],1),
                (b"[console_scripts]\ndemo=fixture:main\n[gui_scripts]\nDemo=fixture:main\n",[],1),
                (b"[console_scripts]\ndemo=fixture:main\n",[scripts+"demo"],1),
                (b"",[scripts+"Demo",scripts+"demo"],1),
                (b"",[scripts+"nested/demo"],2),
                (b"[console_scripts]\nbad name=fixture:main\n",[],2),
            ]
            for entry,paths,code in cases:
                files={**base,**{x:b"synthetic, not executable" for x in paths}}
                if entry:files[root+"entry_points.txt"]=entry
                write_variant(p,files,rec);before=p.read_bytes()
                self.assertTrue(inspect(p)["matched"])
                r=subprocess.run([sys.executable,"-S","-B","-m","packreceipt","wheel-review",str(p),"--require-posix-script-case-unique"],capture_output=True)
                self.assertEqual(r.returncode,code,r.stderr)
                if code<2:
                    v=json.loads(r.stdout)["checks"]["posix_script_case_unique"];self.assertEqual(v["matched"],code==0)
                    if code==1:self.assertEqual(v["collisions"][0]["destination"],"demo")
                self.assertEqual(p.read_bytes(),before)
