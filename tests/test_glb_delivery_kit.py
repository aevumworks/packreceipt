import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile

ROOT=Path(__file__).resolve().parents[1]/"examples"

class GLBDeliveryKit(unittest.TestCase):
    def test_actual_fixed_artifacts(self):
        with tempfile.TemporaryDirectory() as folder:
            d=Path(folder)
            with ZipFile(ROOT/"glb-delivery-kit.zip") as z:
                self.assertEqual(len([n for n in z.namelist() if n.endswith(".glb")]),9)
                for source in ("glb_mesh_roster_review.py","glb_origin_review.py","glb_delivery_demo.py"):
                    self.assertEqual(z.read(source),(ROOT/source).read_bytes())
                z.extractall(d)
            proc=subprocess.run([sys.executable,"-I","-S",str(d/"glb_delivery_demo.py")],capture_output=True)
            self.assertEqual(proc.returncode,0,proc.stderr)
            rows=json.loads(proc.stdout)
            self.assertEqual([r["code"] for r in rows],[1,1,0,1,0,1,0,1,2])
            self.assertEqual(rows[1]["report"]["actual_count"],3)
            self.assertEqual(rows[1]["report"]["expected_count"],3)
            self.assertEqual(rows[-2]["report"]["changed"],["left","right"])
