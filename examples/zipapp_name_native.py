import json,sys,zipapp,hashlib
from packreceipt.zipapp_name_receipt import review
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
names=["app","app.v1","app.v2","app.v1.debug","tool.one","tool.two","plain name","版本.v1","版本.v2",".hidden","a.b.c","a.b.d"]
def build(root,explicit):
    roster=[]
    for i,name in enumerate(names):
        p=root/name;p.mkdir()
        raw=f"# fixture {i}: {name}\nprint({i})\n".encode()
        (p/"__main__.py").write_bytes(raw)
        target=root/(name+".pyz") if explicit else None
        zipapp.create_archive(p,target=target)
        roster.append((name,hashlib.sha256(raw).hexdigest()))
    outputs=[]
    for f in sorted(root.glob("*.pyz")):
        with ZipFile(f) as z:
            outputs.append({"name":f.name,"main_sha256":hashlib.sha256(z.read("__main__.py")).hexdigest()})
    got=review([{"name":n,"main_sha256":h} for n,h in roster],root)
    actual={row["name"]:row["main_sha256"] for row in outputs}
    assert sum(r["status"]=="match" for r in got["results"])==sum(actual.get(n+".pyz")==h for n,h in roster)
    return {"outputs":outputs,"expected":[{"name":name+".pyz","main_sha256":digest} for name,digest in roster],
            "matched":sum(actual.get(name+".pyz")==digest for name,digest in roster),"receipt":got}
with TemporaryDirectory(prefix="zipapp names ") as tmp:
    root=Path(tmp);a=root/"native";b=root/"explicit";a.mkdir();b.mkdir()
    result={"version":sys.version.split()[0],"default":build(a,False),"explicit":build(b,True)}
print(json.dumps(result,ensure_ascii=True,sort_keys=True,indent=2))
