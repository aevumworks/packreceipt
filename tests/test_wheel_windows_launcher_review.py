import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from examples.wheel_tag_replay import write_variant
from packreceipt.wheel_review import inspect
from packreceipt.wheel_script_case_review import windows_launcher_name


class WindowsLauncherReview(unittest.TestCase):
    def test_declared_projection(self):
        with TemporaryDirectory() as d:
            p=Path(d)/"fixture-1.0-py3-none-any.whl"
            root="fixture-1.0.dist-info/"
            rec=root+"RECORD"
            base={root+"WHEEL":b"Wheel-Version: 1.0\nRoot-Is-Purelib: true\nTag: py3-none-any\n",rec:b""}
            cases=[
                (b"[console_scripts]\ndemo=fixture:main\nother=fixture:main\n",False,0),
                (b"[console_scripts]\ndemo=fixture:main\ndemo.py=fixture:other\n",False,1),
                (b"[console_scripts]\nDemo=fixture:main\n[gui_scripts]\ndemo.pyw=fixture:other\n",False,1),
                (b"[console_scripts]\ndemo=fixture:main\ndemo.PY=fixture:other\n",False,0),
                (b"[console_scripts]\ndemo=fixture:main\ndemo.exe=fixture:other\n",False,0),
                (b"[console_scripts]\ndemo.python=fixture:main\ndemo=fixture:other\n",False,1),
                (b"[console_scripts]\npip=fixture:main\n",False,2),
                (b"[console_scripts]\nCON=fixture:main\n",False,2),
                (b"[console_scripts]\ndemo=fixture:main\n",True,2),
            ]
            for entry,raw,code in cases:
                with self.subTest(entry=entry,raw=raw):
                    source={**base,root+"entry_points.txt":entry}
                    if raw:source["fixture-1.0.data/scripts/raw.exe"]=b"not executable"
                    write_variant(p,source,rec);before=p.read_bytes()
                    self.assertTrue(inspect(p)["matched"])
                    r=subprocess.run([sys.executable,"-S","-B","-m","packreceipt","wheel-review",
                                      str(p),"--require-windows-launcher-unique"],capture_output=True)
                    self.assertEqual(r.returncode,code,r.stderr)
                    if code<2:
                        v=json.loads(r.stdout)["checks"]["windows_launcher_unique"]
                        self.assertEqual(v["matched"],code==0)
                        if code==1:self.assertEqual(v["collisions"][0]["destination"],"demo.exe")
                    self.assertEqual(p.read_bytes(),before)

    def test_actual_pip_generator(self):
        import pip
        from pip._internal.operations.install.wheel import PipScriptMaker
        import os
        from importlib.resources import files
        if pip.__version__ != "26.3":
            self.skipTest("native calibration pins pip 26.3")
        names=("demo","demo.py","demo.pyw","demo.PY","demo.exe","demo.python","Demo")
        with TemporaryDirectory() as d:
            for i,name in enumerate(names):
                target=Path(d)/str(i);target.mkdir()
                maker=PipScriptMaker(None,str(target));maker.variants={""};maker.clobber=True;maker.set_mode=False
                if os.name!="nt":
                    # Actual distlib Windows generation branch, not a native Windows filesystem.
                    maker._is_nt=True
                    maker._get_launcher=lambda k: files("pip._vendor.distlib").joinpath(k+"64.exe").read_bytes()
                paths=maker.make(name+"=fictional:main",{"gui":i%2==0})
                self.assertEqual([Path(p).name for p in paths],[windows_launcher_name(name)])
                self.assertEqual(len(list(target.iterdir())),1)
            # Output paths collide, and last writer replaces the launcher payload.
            target=Path(d)/"shared";target.mkdir()
            maker=PipScriptMaker(None,str(target));maker.variants={""};maker.clobber=True;maker.set_mode=False
            if os.name!="nt":
                maker._is_nt=True
                maker._get_launcher=lambda k: files("pip._vendor.distlib").joinpath(k+"64.exe").read_bytes()
            first=Path(maker.make("demo=fictional:first")[0])
            old=first.read_bytes()
            second=Path(maker.make("demo.py=fictional:second")[0])
            self.assertEqual(first,second)
            self.assertNotEqual(old,second.read_bytes())
            self.assertEqual(len(list(target.iterdir())),1)
