import hashlib
import unittest
import subprocess
import sys
import tempfile
from pathlib import Path
from poetry_extra_roster import review

def check(groups, lock):
    project=('[project]\nname="demo"\n[project.optional-dependencies]\n'+groups).encode()
    return review(project,('[extras]\n'+lock).encode(),hashlib.sha256(project).hexdigest())


class ExtraTests(unittest.TestCase):
    def test_normalized_spelling_and_members(self):
        self.assertTrue(check('Dev_Tools=["demo>=1", "two @ file:///tmp/two"]', 'dev-tools=["demo","two"]')["matched"])
        r=check('dev_tools=["demo"]\ndev-tools=["two"]','dev-tools=["demo","two"]')
        self.assertFalse(r["matched"]);self.assertEqual(r["extras"][0]["missing"],[])
        r=check('dev_tools=["demo"]\ndev-tools=["two"]','dev-tools=["two"]')
        self.assertEqual(r["extras"][0]["missing"],["demo"])
        r=check('dev_tools=["demo"]','dev-tools=["two"]')
        self.assertEqual(r["extras"][0]["unexpected"],["two"])
        self.assertFalse(check('dev_tools=["demo"]','dev-tools=["demo"]\ndev_tools=["demo"]')["matched"])
    def test_unsupported_requirements(self):
        for value in ('demo[gui]', 'demo; python_version > "3"', 'demo @ https://example.invalid/pkg.whl'):
            import json
            with self.assertRaises(ValueError):check('dev=['+json.dumps(value)+']','dev=["demo"]')
    def test_cli(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"pyproject.toml";q=Path(d)/"poetry.lock"
            p.write_text('[project]\n[project.optional-dependencies]\ndev_tools=["demo"]\n')
            pin=hashlib.sha256(p.read_bytes()).hexdigest()
            for text,h,code in [('[extras]\ndev-tools=["demo"]',pin,0),
                                ('[extras]\ndev-tools=["other"]',pin,1),
                                ('[extras]\ndev-tools=["demo"]',"0"*64,2)]:
                q.write_text(text);before=p.read_bytes(),q.read_bytes()
                r=subprocess.run([sys.executable,"-S","-B","poetry_extra_roster.py",str(p),str(q),"--source-sha256",h],
                                 capture_output=True,timeout=10)
                self.assertEqual(r.returncode,code,r.stderr)
                self.assertEqual(before,(p.read_bytes(),q.read_bytes()))
    def test_pin(self):
        with self.assertRaises(ValueError):review(b"x",b"y","0"*64)
