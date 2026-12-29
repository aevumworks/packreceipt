"""Optional public anonymous registry metadata capture; no layer downloads."""
import urllib.request,json,hashlib,pathlib,concurrent.futures
import sys
root=pathlib.Path(sys.argv[1]);root.mkdir(parents=True,exist_ok=True);repo='library/alpine'
PIN='sha256:49340b346798875b5592e5d420241f2f9cfba5f47e62ebb1446a1b34734e898f'
with urllib.request.urlopen('https://auth.docker.io/token?service=registry.docker.io&scope=repository:library/alpine:pull',timeout=15) as r: token=json.load(r)['token']
accept='application/vnd.oci.image.index.v1+json, application/vnd.docker.distribution.manifest.list.v2+json, application/vnd.oci.image.manifest.v1+json, application/vnd.docker.distribution.manifest.v2+json'
def fetch(path,digest=None,size=None):
 req=urllib.request.Request('https://registry-1.docker.io/v2/'+repo+'/'+path,headers={'Authorization':'Bearer '+token,'Accept':accept,'User-Agent':'PackReceipt offline metadata study'})
 with urllib.request.urlopen(req,timeout=20) as r:
  raw=r.read(1024*1024+1); observed='sha256:'+hashlib.sha256(raw).hexdigest();header=r.headers.get('Docker-Content-Digest')
 if not (len(raw)<=1024*1024 and (digest is None or observed==digest) and (size is None or len(raw)==size) and (header is None or header==observed)): raise ValueError('metadata identity mismatch')
 return raw,observed
raw,idx=fetch('manifests/'+PIN,PIN);(root/'index.json').write_bytes(raw);data=json.loads(raw)
print('index',idx,'entries',len(data['manifests']),flush=True)
def read(d):
 p=d.get('platform',{}); typ=d.get('annotations',{}).get('vnd.docker.reference.type')
 if typ=='attestation-manifest': return {'platform':p,'attestation':True}
 m,md=fetch('manifests/'+d['digest'],d['digest'],d['size']);(root/(md[7:]+'.json')).write_bytes(m); c=json.loads(m)['config'];x,cd=fetch('blobs/'+c['digest'],c['digest'],c['size']);(root/(cd[7:]+'.json')).write_bytes(x);cfg=json.loads(x)
 return {'platform':p,'config':{k:cfg.get(k) for k in ('os','architecture','variant')},'manifest':md,'config_digest':cd}
with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool: rows=list(pool.map(read,data['manifests']))
print(json.dumps(rows,indent=2)); (root/'observed.json').write_text(json.dumps({'index_digest':idx,'rows':rows},sort_keys=True,indent=2))
