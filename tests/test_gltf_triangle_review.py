import copy,json,struct,tempfile,unittest
from pathlib import Path
from scripts.gltf_triangle_review import inspect,review

def make(doc,data):
    j=json.dumps(doc).encode();j+=b" "*((-len(j))%4)
    return struct.pack("<4sII",b"glTF",2,28+len(j)+len(data))+struct.pack("<II",len(j),0x4e4f534a)+j+struct.pack("<II",len(data),0x004e4942)+data

class TriangleTests(unittest.TestCase):
    def test_exact_sequence_and_refused_scope(self):
        data=struct.pack("<9f3H",0,0,0,1,0,0,0,1,0,0,1,2)+b"\0\0"
        doc={"asset":{"version":"2.0"},"buffers":[{"byteLength":42}],
             "bufferViews":[{"buffer":0,"byteLength":36},{"buffer":0,"byteOffset":36,"byteLength":6}],
             "accessors":[{"bufferView":0,"componentType":5126,"count":3,"type":"VEC3","min":[0,0,0],"max":[1,1,0]},
                          {"bufferView":1,"componentType":5123,"count":3,"type":"SCALAR"}],
             "meshes":[{"primitives":[{"attributes":{"POSITION":0},"indices":1}]}],
             "nodes":[{"mesh":0}],"scenes":[{"nodes":[0]}],"scene":0}
        with tempfile.TemporaryDirectory() as td:
            a=Path(td)/"a.glb";b=Path(td)/"b.glb";a.write_bytes(make(doc,data));b.write_bytes(a.read_bytes())
            self.assertTrue(review(a,b)["matched"])
            b.write_bytes(make(doc,data[:36]+struct.pack("<3H",0,2,1)+b"\0\0"))
            self.assertFalse(review(a,b)["matched"])
            for path,key,value in [("buffers","uri","external.bin"),("nodes","translation",[1,0,0]),("accessors","byteOffset",100)]:
                bad=copy.deepcopy(doc);bad[path][0][key]=value;b.write_bytes(make(bad,data))
                with self.assertRaises(ValueError):inspect(b)
            b.write_bytes(make(doc,data[:36]+struct.pack("<3H",0,1,8)+b"\0\0"))
            with self.assertRaises(ValueError):inspect(b)

    def test_strided_vertex_binding_and_extent(self):
        packed=[0,0,0,1,0,0,0,1,0]
        reordered=[0,0,0,0,1,0,1,0,0]
        tuples=[v for i in range(0,9,3) for v in packed[i:i+3]+reordered[i:i+3]]
        data=struct.pack("<18f3H",*tuples,0,1,2)+b"\0\0"
        doc={"asset":{"version":"2.0"},"buffers":[{"byteLength":78}],
             "bufferViews":[{"buffer":0,"byteLength":72,"byteStride":24,"target":34962},
                            {"buffer":0,"byteOffset":72,"byteLength":6,"target":34963}],
             "accessors":[{"bufferView":0,"componentType":5126,"count":3,"type":"VEC3","min":[0,0,0],"max":[1,1,0]},
                          {"bufferView":1,"componentType":5123,"count":3,"type":"SCALAR"}],
             "meshes":[{"primitives":[{"attributes":{"POSITION":0},"indices":1}]}],
             "nodes":[{"mesh":0}],"scenes":[{"nodes":[0]}],"scene":0}
        with tempfile.TemporaryDirectory() as td:
            a=Path(td)/"a.glb";b=Path(td)/"b.glb";a.write_bytes(make(doc,data))
            b.write_bytes(a.read_bytes());self.assertTrue(review(a,b)["matched"])
            alt=copy.deepcopy(doc);alt["accessors"][0]["byteOffset"]=12
            b.write_bytes(make(alt,data));self.assertFalse(review(a,b)["matched"])
            for struct_key,index,key,value in [
                ("bufferViews",0,"byteStride",8),("bufferViews",0,"byteStride",25),
                ("bufferViews",0,"byteStride",256),("bufferViews",0,"byteLength",59),
                ("bufferViews",1,"byteStride",4),("accessors",0,"byteOffset",2),
                ("accessors",0,"byteOffset",24)]:
                bad=copy.deepcopy(doc);bad[struct_key][index][key]=value
                b.write_bytes(make(bad,data))
                with self.subTest(key=key,value=value),self.assertRaises(ValueError):inspect(b)

    def test_default_morph_pose_opt_in_and_invalid_controls(self):
        data=struct.pack("<18f3H",0,0,0,1,0,0,0,1,0,
                         0,0,1,0,0,0,0,0,0,0,1,2)+b"\0\0"
        doc={"asset":{"version":"2.0"},"buffers":[{"byteLength":78}],
             "bufferViews":[{"buffer":0,"byteLength":36},{"buffer":0,"byteOffset":36,"byteLength":36},
                            {"buffer":0,"byteOffset":72,"byteLength":6}],
             "accessors":[{"bufferView":0,"componentType":5126,"count":3,"type":"VEC3","min":[0,0,0],"max":[1,1,0]},
                          {"bufferView":1,"componentType":5126,"count":3,"type":"VEC3","min":[0,0,0],"max":[0,0,1]},
                          {"bufferView":2,"componentType":5123,"count":3,"type":"SCALAR"}],
             "meshes":[{"weights":[1],"primitives":[{"attributes":{"POSITION":0},"indices":2,"targets":[{"POSITION":1}]}]}],
             "nodes":[{"mesh":0}],"scenes":[{"nodes":[0]}],"scene":0}
        with tempfile.TemporaryDirectory() as td:
            a=Path(td)/"a.glb";b=Path(td)/"b.glb";a.write_bytes(make(doc,data));b.write_bytes(a.read_bytes())
            with self.assertRaises(ValueError):inspect(a)
            self.assertTrue(review(a,b,default_morph_pose=True)["matched"])
            override=copy.deepcopy(doc);override["nodes"][0]["weights"]=[0]
            b.write_bytes(make(override,data))
            self.assertFalse(review(a,b,default_morph_pose=True)["matched"])
            for field,value in [("weights",[1,0]),("weights",[True]),("weights",[5]),("weights",[float("nan")]),
                                ("translation",[1,2,3])]:
                bad=copy.deepcopy(doc);bad["nodes"][0][field]=value
                b.write_bytes(make(bad,data))
                with self.subTest(field=field,value=value),self.assertRaises(ValueError):inspect(b,default_morph_pose=True)
            bad=copy.deepcopy(doc);bad["meshes"][0]["primitives"][0]["targets"][0]["NORMAL"]=1
            b.write_bytes(make(bad,data))
            with self.assertRaises(ValueError):inspect(b,default_morph_pose=True)
            bad=copy.deepcopy(doc);bad["accessors"][1]["count"]=2
            b.write_bytes(make(bad,data))
            with self.assertRaises(ValueError):inspect(b,default_morph_pose=True)
