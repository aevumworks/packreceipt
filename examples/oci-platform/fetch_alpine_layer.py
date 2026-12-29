import urllib.request,urllib.parse,json,hashlib,pathlib
import sys
ROOT=pathlib.Path(sys.argv[1]);ROOT.mkdir(parents=True,exist_ok=True);D='sha256:710f3da1112f360bed5d2908205aeee86b9d04ecd471354cf7049a2f0bdb5c72';SIZE=3794375
class Redirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,req,fp,code,msg,headers,newurl):
  if urllib.parse.urlparse(newurl).scheme!='https': raise ValueError('non-HTTPS redirect')
  result=super().redirect_request(req,fp,code,msg,headers,newurl)
  if result and urllib.parse.urlparse(req.full_url).netloc!=urllib.parse.urlparse(newurl).netloc: result.remove_header('Authorization')
  return result
try:
 opener=urllib.request.build_opener(Redirect)
 with opener.open('https://auth.docker.io/token?service=registry.docker.io&scope=repository:library/alpine:pull',timeout=15) as r: token=json.load(r)['token']
 req=urllib.request.Request('https://registry-1.docker.io/v2/library/alpine/blobs/'+D,headers={'Authorization':'Bearer '+token,'User-Agent':'PackReceipt offline layer receipt'})
 with opener.open(req,timeout=30) as r: raw=r.read(SIZE+1)
 if len(raw)!=SIZE or 'sha256:'+hashlib.sha256(raw).hexdigest()!=D: raise ValueError('layer descriptor mismatch')
 (ROOT/(D[7:]+'.blob')).write_bytes(raw); print('verified layer bytes',len(raw),D)
except (OSError,ValueError,KeyError) as exc:
 print("Public layer capture unavailable:",type(exc).__name__,file=sys.stderr);sys.exit(2)
