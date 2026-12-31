import unittest
from examples.gltf_cubic_translation_review import controls

class CubicControls(unittest.TestCase):
    def test_unequal_segment_compensation(self):
        t=[0,1,3];v=[(0,0,0),(0,0,0),(6,-3,3),(6,3,0),(4,2,0),(3,6,-3),(-3,6,3),(2,5,1),(0,0,0)]
        w=list(v);w[2]=(3,-1.5,1.5);w[3]=(3,1.5,0);w[5]=(6,12,-6);w[6]=(-6,12,6)
        self.assertEqual(controls(t,v),controls([0,2,3],w));self.assertNotEqual(controls(t,v),controls([0,2,3],v))
        w[3]=v[3];self.assertNotEqual(controls(t,v),controls([0,2,3],w))

    def test_actual_bounded_converter_and_cli(self):
        import hashlib,json,struct,subprocess,sys,tempfile
        from pathlib import Path
        from examples.try_receipts import pack_glb
        from examples.gltf_cubic_translation_review import parse,review
        from examples.gltf_cubic_translation_retime import retime
        t=[0,1,3]
        v=[(0,0,0),(0,0,0),(6,-3,3),(6,3,0),(4,2,0),(3,6,-3),(-3,6,3),(2,5,1),(0,0,0)]
        data=struct.pack("<3f",*t)+b"".join(struct.pack("<3f",*x) for x in v)
        d={"asset":{"version":"2.0"},"buffers":[{"byteLength":len(data)}],
           "bufferViews":[{"buffer":0,"byteOffset":0,"byteLength":12},{"buffer":0,"byteOffset":12,"byteLength":108}],
           "accessors":[{"bufferView":0,"componentType":5126,"count":3,"type":"SCALAR","min":[0],"max":[3]},
                        {"bufferView":1,"componentType":5126,"count":9,"type":"VEC3"}],
           "nodes":[{"name":"animated"}],"scenes":[{"nodes":[0]}],"scene":0,
           "animations":[{"samplers":[{"input":0,"output":1,"interpolation":"CUBICSPLINE"}],
                          "channels":[{"sampler":0,"target":{"node":0,"path":"translation"}}]}]}
        raw=pack_glb(d,data);pin=hashlib.sha256(raw).hexdigest()
        for schedule in ([0,2,3],[0,1,5],[1,3,7],[0,.5,1.5]):
            result=retime(raw,pin,list(schedule),1e-6)
            u,w=parse(result)
            self.assertEqual(u,list(schedule))
            self.assertEqual(controls(t,v),controls(u,w))
        for schedule in ([0,0,3],[0,.1,3],[0,1],[0,1,1000001]):
            with self.assertRaises(ValueError):retime(raw,pin,list(schedule),1e-6)
        with self.assertRaises(ValueError):retime(raw,"0"*64,[0,2,3],1e-6)
        with tempfile.TemporaryDirectory() as td:
            source=Path(td)/"source.glb";received=Path(td)/"retimed.glb";source.write_bytes(raw)
            cmd=[sys.executable,"-S","-B","-m","examples.gltf_cubic_translation_retime",str(source),
                 "--require-approved-sha256",pin,"--expected-times","[0,2,3]","--tolerance","0.000001"]
            exact=subprocess.run(cmd,capture_output=True)
            self.assertEqual(exact.returncode,0,exact.stderr)
            received.write_bytes(exact.stdout)
            self.assertTrue(review(source,received,pin,[0,2,3],1e-6)["matches"])
            self.assertEqual(source.read_bytes(),raw)
            cmd[-3]="[0,0,3]"
            bad=subprocess.run(cmd,capture_output=True)
            self.assertEqual((bad.returncode,bad.stdout),(2,b""))
