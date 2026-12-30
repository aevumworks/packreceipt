"""Exact ordered indexed position receipt for a deliberately simple GLB2 subset."""
import argparse,hashlib,json,math,struct,sys
from pathlib import Path

LIMIT=16*1024*1024


def unique(pairs):
    out={}
    for k,v in pairs:
        if k in out:raise ValueError("duplicate JSON member")
        out[k]=v
    return out


def reject_constant(_):
    raise ValueError("nonfinite JSON")

def integer(x,lo,hi):
    if type(x) is not int or not lo<=x<=hi:raise ValueError("invalid bounded integer")
    return x


def keys(obj,allowed,required=()):
    if not isinstance(obj,dict) or obj.keys()-set(allowed) or not set(required)<=obj.keys():
        raise ValueError("unsupported object structure")


class _Accessor:
    """Bounded accessor for an already validated embedded buffer."""
    def __init__(self,data,start,stride,fmt,count):
        self.data,self.start,self.stride,self.fmt,self.count=data,start,stride,fmt,count
        self.layout=struct.Struct(fmt)

    def __len__(self):return self.count

    def __getitem__(self,i):
        if not 0<=i<self.count:raise IndexError(i)
        return self.layout.unpack_from(self.data,self.start+i*self.stride)

    def __iter__(self):
        if self.stride==self.layout.size:
            return self.layout.iter_unpack(memoryview(self.data)[self.start:self.start+self.count*self.stride])
        return (self[i] for i in range(self.count))


def _bounds(values,finite=False):
    first=None
    for value in values:
        if finite and any(not math.isfinite(x) for x in value):raise ValueError("nonfinite position")
        if first is None:
            first=value;lo=list(value);hi=list(value)
        else:
            for k,x in enumerate(value):
                if x<lo[k]:lo[k]=x
                if x>hi[k]:hi[k]=x
    return [lo,hi]


def inspect(path, expected_sha256=None, *, default_morph_pose=False):
    with Path(path).open("rb") as f:raw=f.read(LIMIT+1)
    if not 28<=len(raw)<=LIMIT:raise ValueError("GLB byte budget")
    digest=hashlib.sha256(raw).hexdigest()
    if expected_sha256 is not None and expected_sha256!=digest:
        raise ValueError("approved GLB SHA-256 mismatch")
    magic,version,length=struct.unpack_from("<4sII",raw)
    if (magic,version,length)!=(b"glTF",2,len(raw)):raise ValueError("GLB header")
    n,t=struct.unpack_from("<II",raw,12)
    if t!=0x4e4f534a or n%4 or not 0<n<=1024*1024 or 20+n+8>len(raw):
        raise ValueError("JSON chunk")
    size,kind=struct.unpack_from("<II",raw,20+n)
    if kind!=0x004e4942 or size%4 or 28+n+size!=len(raw):raise ValueError("BIN chunk")
    doc=json.loads(raw[20:20+n].decode("utf-8"),object_pairs_hook=unique,parse_constant=reject_constant)
    data=memoryview(raw)[28+n:]
    keys(doc,("asset","buffers","bufferViews","accessors","meshes","nodes","scenes","scene"),
         ("asset","buffers","bufferViews","accessors","meshes","nodes","scenes","scene"))
    keys(doc["asset"],("version","generator"),("version",))
    if doc["asset"]["version"]!="2.0" or type(doc["scene"]) is not int or doc["scene"]!=0:
        raise ValueError("GLB version/default scene")
    if doc["scenes"]!=[{"nodes":[0]}] or not isinstance(doc["nodes"],list) or len(doc["nodes"])!=1:
        raise ValueError("one identity mesh node required")
    node=doc["nodes"][0]
    keys(node,("mesh","weights") if default_morph_pose else ("mesh",),("mesh",))
    if node["mesh"]!=0:raise ValueError("one identity mesh node required")
    if type(doc["scenes"][0]["nodes"][0]) is not int or type(doc["nodes"][0]["mesh"]) is not int:
        raise ValueError("invalid scene indices")
    buffers=doc["buffers"]
    if not isinstance(buffers,list) or len(buffers)!=1:raise ValueError("one embedded buffer required")
    keys(buffers[0],("byteLength",),("byteLength",))
    used=integer(buffers[0]["byteLength"],1,size)
    if size-used>3 or any(data[used:]):raise ValueError("invalid BIN padding")
    if not isinstance(doc["meshes"],list) or len(doc["meshes"])!=1:raise ValueError("one mesh required")
    mesh=doc["meshes"][0];keys(mesh,("primitives","weights") if default_morph_pose else ("primitives",),("primitives",))
    if not isinstance(mesh["primitives"],list) or len(mesh["primitives"])!=1:raise ValueError("one primitive required")
    prim=mesh["primitives"][0];keys(prim,("attributes","indices","mode","targets") if default_morph_pose else ("attributes","indices","mode"),("attributes","indices"))
    if prim.get("mode",4)!=4 or type(prim.get("mode",4)) is not int:raise ValueError("triangles only")
    keys(prim["attributes"],("POSITION",),("POSITION",))
    views,acc=doc["bufferViews"],doc["accessors"]
    if not isinstance(views,list) or not isinstance(acc,list) or not 1<=len(views)<=128 or not 1<=len(acc)<=128:
        raise ValueError("metadata budget")
    # Restrict all declared entries: no unseen external/sparse or extension semantics.
    for v in views:
        keys(v,("buffer","byteOffset","byteLength","target","byteStride"),("buffer","byteLength"))
        if integer(v["buffer"],0,0)!=0:raise ValueError("embedded only")
        off=integer(v.get("byteOffset",0),0,used);length=integer(v["byteLength"],1,used)
        if off+length>used:raise ValueError("view outside buffer")
        if "byteStride" in v and (integer(v["byteStride"],4,252)%4 or v.get("target",34962)!=34962):
            raise ValueError("invalid vertex view stride")
    for a in acc:
        keys(a,("bufferView","byteOffset","componentType","count","type","min","max","normalized"),
             ("bufferView","componentType","count","type"))
        if a.get("normalized",False) is not False:raise ValueError("normalized unavailable")
    def load(number,position):
        a=acc[integer(number,0,len(acc)-1)];v=views[integer(a["bufferView"],0,len(views)-1)]
        c=a["componentType"];count=integer(a["count"],1,100000 if position else 300000)
        if position:
            if (c,a["type"])!=(5126,"VEC3"):raise ValueError("FLOAT VEC3 positions required")
            fmt="<3f";width=12;alignment=4
        else:
            if c not in (5121,5123,5125) or a["type"]!="SCALAR" or count%3:
                raise ValueError("integer triangle indices required")
            fmt={5121:"<B",5123:"<H",5125:"<I"}[c];width=struct.calcsize(fmt);alignment=width
        relative=integer(a.get("byteOffset",0),0,v["byteLength"])
        start=v.get("byteOffset",0)+relative
        stride=v.get("byteStride",width)
        if ("byteStride" in v and not position) or stride<width:
            raise ValueError("stride incompatible with accessor")
        if start%alignment or relative%alignment or relative+(count-1)*stride+width>v["byteLength"]:
            raise ValueError("accessor alignment or extent")
        values=_Accessor(data,start,stride,fmt,count)
        bounds=_bounds(values,finite=position) if position or "min" in a or "max" in a else [None,None]
        for label,want in zip(("min","max"),bounds):
            if position or label in a:
                got=a.get(label)
                if not isinstance(got,list) or any(type(x) not in (int,float) for x in got) or got!=want:
                    raise ValueError("declared accessor bounds do not match")
        return values,bounds
    pos,bounds=load(prim["attributes"]["POSITION"],True)
    ids,_=load(prim["indices"],False)
    if default_morph_pose:
        targets=prim.get("targets",[])
        if not isinstance(targets,list) or len(targets)>16 or ("targets" in prim and not targets):
            raise ValueError("morph target budget")
        def weights(obj):
            w=obj.get("weights",[0]*len(targets))
            if not isinstance(w,list) or len(w)!=len(targets) or any(type(x) not in (float,int) or not -4<=x<=4 for x in w):
                raise ValueError("unsupported morph weight")
            if "weights" in obj and not targets:raise ValueError("weights without targets")
            return w
        mw=weights(mesh)
        nw=weights(node) if "weights" in node else mw
        deltas=[]
        for target in targets:
            keys(target,("POSITION",),("POSITION",))
            values,_=load(target["POSITION"],True)
            if len(values)!=len(pos):raise ValueError("morph vertex count mismatch")
            deltas.append(values)
        if targets:
            posed=bytearray(12*len(pos))
            for i,p in enumerate(pos):
                accum=[0.0]*3
                for delta,w in zip(deltas,nw):
                    if w==0:continue
                    value=delta[i]
                    for k in range(3):accum[k]+=value[k]*w
                # Round the evaluated local position to IEEE float32, just as
                # the native CPU comparison does. Not a shader precision claim.
                point=struct.unpack("<3f",struct.pack("<3f",*(p[k]+accum[k] for k in range(3))))
                if any(not math.isfinite(x) for x in point):raise ValueError("nonfinite morphed position")
                struct.pack_into("<3f",posed,i*12,*point)
            pos=_Accessor(posed,0,12,"<3f",len(pos));bounds=_bounds(pos)
    h=hashlib.sha256()
    # Positions have already been validated as finite little-endian
    # float32 triples (or explicitly rounded to float32 for morph poses).
    # Their twelve raw bytes are exactly the former unpack/repack result,
    # including signed zero and subnormal values. Ignore stride padding.
    view=memoryview(pos.data)
    chunk=bytearray()
    for (idx,) in ids:
        if idx>=len(pos):raise ValueError("index outside position inventory")
        start=pos.start+idx*pos.stride
        chunk.extend(view[start:start+12])
        if len(chunk)>=65532:
            h.update(chunk)
            chunk.clear()
    h.update(chunk)
    return {"vertices":len(pos),"triangles":len(ids)//3,"bounds":bounds,
            "ordered_position_sha256":h.hexdigest(),"bin_sha256":hashlib.sha256(data).hexdigest(),"glb_sha256":digest}


def review(approved,received,expected_sha256=None, *, default_morph_pose=False):
    a,b=inspect(approved,expected_sha256,default_morph_pose=default_morph_pose),inspect(received,default_morph_pose=default_morph_pose)
    return {"scope":"ordered_triangle_default_morph_pose_f32" if default_morph_pose else "ordered_triangle_local_position_sequence","matched":a["triangles"]==b["triangles"] and a["ordered_position_sha256"]==b["ordered_position_sha256"],
            "approved":a,"received":b}


def run(approved,received,expected_sha256=None, *, default_morph_pose=False):
    try:r=review(approved,received,expected_sha256,default_morph_pose=default_morph_pose)
    except (OSError,ValueError,TypeError,IndexError,KeyError,struct.error,RecursionError,OverflowError):
        print("GLB triangle evidence unavailable",file=sys.stderr)
        return 2
    print(json.dumps(r,sort_keys=True));return int(not r["matched"])


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("approved",type=Path);p.add_argument("received",type=Path)
    p.add_argument("--require-approved-sha256",help="independently approved GLB byte hash")
    p.add_argument("--default-morph-pose",action="store_true",help="opt in to bounded default local morph-position receipt")
    a=p.parse_args()
    return run(a.approved,a.received,a.require_approved_sha256,default_morph_pose=a.default_morph_pose)

if __name__=="__main__":raise SystemExit(main())
