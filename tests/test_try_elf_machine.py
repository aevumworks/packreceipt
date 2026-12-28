import json
from pathlib import Path
import subprocess
import sys
import unittest
class ElfTrial(unittest.TestCase):
    def test_no_site_machine_trial(self):
        root=Path(__file__).resolve().parents[1]
        p=subprocess.run([sys.executable,"-S","-B","-m","examples.try_elf_machine"],cwd=root,capture_output=True,timeout=45)
        self.assertEqual(p.returncode,0,p.stderr)
        r=json.loads(p.stdout)
        self.assertEqual(r,json.loads((root/"examples/try-elf-machine-observed.json").read_text()))
        self.assertEqual(r["verdict_count"],16)
