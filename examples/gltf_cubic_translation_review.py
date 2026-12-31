"""Verify local translation-curve shape across explicitly approved GLB key retiming."""
import argparse,hashlib,json,math,struct
from pathlib import Path
from packreceipt.gltf_triangle_review import unique,reject_constant,integer,keys,LIMIT


def load(path,pin=None):
    with Path(path).open('rb') as f:raw=f.read(LIMIT+1)
    return parse(raw,pin)


def parse(raw,pin=None):
    if not 28<=len(raw)<=LIMIT or struct.unpack_from('<4sII',raw)!=(b'glTF',2,len(raw)):raise ValueError('bounded GLB2 required')
    if pin is not None and hashlib.sha256(raw).hexdigest()!=pin:raise ValueError('approved source digest mismatch')
    n,t=struct.unpack_from('<II',raw,12)
    if t!=0x4e4f534a or not 0<n<=1024*1024 or n%4 or 28+n>len(raw):raise ValueError('JSON chunk')
    size,kind=struct.unpack_from('<II',raw,20+n)
    if kind!=0x004e4942 or size%4 or 28+n+size!=len(raw):raise ValueError('embedded BIN chunk')
    d=json.loads(raw[20:20+n].decode('utf8'),object_pairs_hook=unique,parse_constant=reject_constant);data=raw[28+n:]
    keys(d,('asset','buffers','bufferViews','accessors','nodes','scenes','scene','animations'),('asset','buffers','bufferViews','accessors','nodes','scenes','scene','animations'))
    keys(d['asset'],('version','generator'),('version',))
    if d['asset']['version']!='2.0' or d['scene']!=0 or d['scenes']!=[{'nodes':[0]}] or d['nodes']!=[{'name':'animated'}]:raise ValueError('single translation-only node contract')
    if d['buffers']!=[{'byteLength':size}] or len(d['bufferViews'])!=2 or len(d['accessors'])!=2 or len(d['animations'])!=1:raise ValueError('bounded track layout')
    anim=d['animations'][0];keys(anim,('name','samplers','channels'),('samplers','channels'))
    if anim['channels']!=[{'sampler':0,'target':{'node':0,'path':'translation'}}] or anim['samplers']!=[{'input':0,'output':1,'interpolation':'CUBICSPLINE'}]:raise ValueError('one cubic translation track required')
    def array(i,typ,width):
        a=d['accessors'][i];v=d['bufferViews'][i];keys(a,('bufferView','componentType','count','type','min','max'),('bufferView','componentType','count','type'));keys(v,('buffer','byteOffset','byteLength'),('buffer','byteOffset','byteLength'))
        count=integer(a['count'],1,3000);off=integer(v['byteOffset'],0,size);length=integer(v['byteLength'],1,size)
        if a['bufferView']!=i or a['componentType']!=5126 or a['type']!=typ or v['buffer']!=0 or off%4 or length!=width*count*4 or off+length>size:raise ValueError('packed float data only')
        out=[struct.unpack_from('<'+'f'*width,data,off+j*width*4) for j in range(count)]
        if any(not math.isfinite(x) or abs(x)>1e6 for row in out for x in row):raise ValueError('finite bounded values required')
        return out
    times=[r[0] for r in array(0,'SCALAR',1)];values=array(1,'VEC3',3)
    if d['bufferViews'][0]['byteOffset']!=0 or d['bufferViews'][1]['byteOffset']!=4*len(times) or size!=4*len(times)+12*len(values):raise ValueError('exact packed buffer roster')
    if not 2<=len(times)<=1000 or len(values)!=3*len(times) or times[0]<0 or any(a>=b for a,b in zip(times,times[1:])):raise ValueError('strictly increasing complete key roster')
    if d['accessors'][0].get('min')!=[times[0]] or d['accessors'][0].get('max')!=[times[-1]]:raise ValueError('declared time bounds')
    return times,values


def controls(times,values):
    out=[]
    for i,(a,b) in enumerate(zip(times,times[1:])):
        dt=b-a;p=values[3*i+1];q=values[3*(i+1)+1];u=values[3*i+2];v=values[3*(i+1)]
        out.append([p,tuple(p[j]+dt*u[j]/3 for j in range(3)),tuple(q[j]-dt*v[j]/3 for j in range(3)),q])
    return out


def review(approved,received,pin,expected_times,tolerance):
    t,a=load(approved,pin);u,b=load(received)
    if type(expected_times) is not list or len(expected_times)!=len(t) or any(type(x) not in (int,float) or not 0<=x<=1e6 for x in expected_times) or any(x>=y for x,y in zip(expected_times,expected_times[1:])) or type(tolerance) not in (int,float) or not 0<=tolerance<=.01:raise ValueError('explicit bounded retime and tolerance')
    ac=controls(t,a);bc=controls(u,b);same_count=len(ac)==len(bc)
    errors=[max(abs(x-y) for p,q in zip(s,r) for x,y in zip(p,q)) for s,r in zip(ac,bc)] if same_count else []
    return {'matches':same_count and u==expected_times and all(e<=tolerance for e in errors),'time_matches':u==expected_times,'segment_count_matches':same_count,'changed_segments':[i+1 for i,e in enumerate(errors) if e>tolerance],'max_control_error':max(errors,default=None),'scope':'piecewise_translation_bezier_controls'}


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('approved');p.add_argument('received');p.add_argument('--require-approved-sha256',required=True);p.add_argument('--expected-times',required=True);p.add_argument('--tolerance',required=True,type=float);a=p.parse_args()
    try:r=review(a.approved,a.received,a.require_approved_sha256,json.loads(a.expected_times),a.tolerance)
    except (OSError,ValueError,TypeError,KeyError,IndexError,struct.error,RecursionError):p.exit(2,'cubic translation evidence unavailable\n')
    print(json.dumps(r,sort_keys=True));return int(not r['matches'])
if __name__=='__main__':raise SystemExit(main())
