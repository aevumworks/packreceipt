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

    def test_large_morph_receipt_matches_independent_packed_positions(self):
        import hashlib
        count=3000
        base=[(float(i%11),float(i%7),-0.0) for i in range(count)]
        deltas=[[(0.0,0.0,float(i%3)) for i in range(count)],
                [(float(i%5),0.0,0.0) for i in range(count)]]
        arrays=[base,*deltas]
        data=b"".join(struct.pack("<3f",*p) for arr in arrays for p in arr)
        ids=list(reversed(range(count)))
        data+=struct.pack("<"+"I"*count,*ids)
        views=[dict(buffer=0,byteOffset=i*count*12,byteLength=count*12) for i in range(3)]
        views.append(dict(buffer=0,byteOffset=3*count*12,byteLength=count*4))
        acc=[dict(bufferView=i,componentType=5126,count=count,type="VEC3",
                  min=list(map(min,zip(*arr))),max=list(map(max,zip(*arr)))) for i,arr in enumerate(arrays)]
        acc.append(dict(bufferView=3,componentType=5125,count=count,type="SCALAR",min=[0],max=[count-1]))
        doc=dict(asset={"version":"2.0"},buffers=[dict(byteLength=len(data))],bufferViews=views,
                 accessors=acc,meshes=[{"weights":[.5,-.25],"primitives":[{"attributes":{"POSITION":0},"indices":3,"targets":[{"POSITION":1},{"POSITION":2}]}]}],
                 nodes=[{"mesh":0}],scenes=[{"nodes":[0]}],scene=0)
        want=[(x-.25*deltas[1][i][0],y,.5*deltas[0][i][2]) for i,(x,y,z) in enumerate(base)]
        expected=hashlib.sha256(b"".join(struct.pack("<3f",*want[i]) for i in ids)).hexdigest()
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/"fixture.glb";p.write_bytes(make(doc,data))
            got=inspect(p,default_morph_pose=True)
            self.assertEqual(got["ordered_position_sha256"],expected)
            self.assertEqual(got["triangles"],count//3)
            self.assertEqual(got["bounds"],[list(map(min,zip(*want))),list(map(max,zip(*want)))])

    def test_chunked_raw_position_bytes_match_independent_float_oracle(self):
        import hashlib,random
        rng=random.Random(41)
        # Float32 signed zero, positive/negative subnormal, and max finite.
        words=(0,0x80000000,1,0x80000001,0x7f7fffff,0xff7fffff,0x3f800000)
        packed=[struct.pack("<3I",*[rng.choice(words) for _ in range(3)]) for _ in range(17)]
        points=[struct.unpack("<3f",p) for p in packed]
        for stride in (12,24):
            for component,fmt in ((5121,"B"),(5123,"H"),(5125,"I")):
                ids=[rng.randrange(len(points)) for _ in range(5463)]
                vertices=b"".join(p+b"\x99"*(stride-12) for p in packed)
                indices=struct.pack("<"+fmt*len(ids),*ids)
                data=vertices+indices
                length=len(data);data+=b"\0"*((-length)%4)
                views=[dict(buffer=0,byteLength=len(vertices),**({"byteStride":stride} if stride!=12 else {})),
                       dict(buffer=0,byteOffset=len(vertices),byteLength=len(indices))]
                bounds=[list(map(min,zip(*points))),list(map(max,zip(*points)))]
                doc=dict(asset={"version":"2.0"},buffers=[dict(byteLength=length)],bufferViews=views,
                         accessors=[dict(bufferView=0,componentType=5126,count=len(points),type="VEC3",min=bounds[0],max=bounds[1]),
                                    dict(bufferView=1,componentType=component,count=len(ids),type="SCALAR")],
                         meshes=[{"primitives":[{"attributes":{"POSITION":0},"indices":1}]}],
                         nodes=[{"mesh":0}],scenes=[{"nodes":[0]}],scene=0)
                expected=hashlib.sha256(b"".join(struct.pack("<3f",*points[i]) for i in ids)).hexdigest()
                with tempfile.TemporaryDirectory() as td:
                    p=Path(td)/"fixture.glb";p.write_bytes(make(doc,data))
                    got=inspect(p)
                    self.assertEqual(got["ordered_position_sha256"],expected)
                    self.assertEqual(got["bounds"],bounds)
                    self.assertEqual(got["triangles"],len(ids)//3)
                    # Last index invalid after a complete hash chunk.
                    invalid=vertices+struct.pack("<"+fmt*len(ids),*ids[:-1],len(points))
                    p.write_bytes(make(doc,invalid+b"\0"*((-len(invalid))%4)))
                    with self.assertRaises(ValueError):inspect(p)
