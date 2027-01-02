from decimal import Decimal
import json
from pathlib import Path
import struct
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"examples"))
from glb_origin_review import review


def fixture(nodes,roots,animations=None):
    doc=dict(asset={"version":"2.0"},nodes=nodes,meshes=[{}],scenes=[{"nodes":roots}],scene=0)
    if animations is not None:doc["animations"]=animations
    body=json.dumps(doc).encode();body+=b" "*(-len(body)%4)
    return struct.pack("<4sIII4s",b"glTF",2,len(body)+20,len(body),b"JSON")+body


class OriginReview(unittest.TestCase):
    def test_exact_parent_translation(self):
        raw=fixture([{"translation":[0.1,2,0],"children":[1]},
                     {"name":"cube","mesh":0,"translation":[0.2,-2,0]}],[0])
        self.assertTrue(review(raw,{"cube":[Decimal("0.3"),0,0]})["accepted"])
        self.assertEqual(review(raw,{"cube":[Decimal("0.30000000000000004"),0,0]})["changed"],["cube"])

    def test_unsupported(self):
        for field in ("rotation","scale","matrix","skin","extensions"):
            raw=fixture([{"name":"x","mesh":0,field:[]}],[0])
            with self.assertRaises(ValueError):review(raw,{"x":[0,0,0]})
        with self.assertRaises(ValueError):review(fixture([{"name":"x","mesh":0}],[0],[{}]),{"x":[0,0,0]})

    def test_native_observation(self):
        r=json.loads((ROOT/"examples/blender-glb-origins-observed.json").read_text())
        self.assertEqual([c["code"] for c in r["cases"]],[0,1,0,1,2])
        self.assertTrue(all(c["mesh_names"]==["left","right"] for c in r["cases"]))
        self.assertEqual(r["cases"][3]["receipt"]["changed"],["left","right"])
