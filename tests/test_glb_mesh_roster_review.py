import json
from pathlib import Path
import struct
import sys
import unittest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"examples"))
from glb_mesh_roster_review import names,review


def fixture(nodes,roots):
    body=json.dumps(dict(asset={"version":"2.0"},nodes=nodes,meshes=[{}],scenes=[{"nodes":roots}],scene=0)).encode()
    body+=b" "*(-len(body)%4)
    return struct.pack("<4sIII4s",b"glTF",2,len(body)+20,len(body),b"JSON")+body


class MeshRoster(unittest.TestCase):
    def test_identity_not_count(self):
        raw=fixture([{"name":"group","children":[1]},{"name":"x","mesh":0},{"name":"unused","mesh":0}],[0])
        self.assertEqual(names(raw),{"x"})
        self.assertTrue(review(raw,{"x"})["accepted"])
        self.assertEqual(review(raw,{"y"})["missing"],["y"])
        for nodes,roots in [([{"children":[0]}],[0]),([{"name":"x","mesh":0},{"name":"x","mesh":0}],[0,1])]:
            with self.assertRaises(ValueError):names(fixture(nodes,roots))

    def test_native_observation(self):
        r=json.loads((ROOT/"examples/blender-glb-visibility-observed.json").read_text())
        self.assertEqual(len(r["cases"]),4)
        x={c["policy"]:c["render_contract"] for c in r["cases"]}
        self.assertTrue(x["renderable"]["accepted"])
        self.assertFalse(x["visible"]["accepted"])
        self.assertEqual(x["visible"]["actual_count"],x["renderable"]["actual_count"])
        self.assertEqual(len(x["visible"]["extra"]),2)
        self.assertEqual(len(x["visible"]["missing"]),2)
