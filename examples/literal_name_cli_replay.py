"""Compare the installed, portable, and source command on invented files."""
import argparse,json,subprocess,sys,tempfile
from pathlib import Path
from packreceipt.literal_name_delivery import inventory
def replay(zipapp,installed_python=None):
    repo=Path(__file__).resolve().parents[1]
    modes=[("source",[sys.executable,"-S","-B","-m","packreceipt"],repo),
           ("zipapp",[sys.executable,"-S","-B",str(Path(zipapp).resolve())],None)]
    if installed_python:modes.append(("installed",[str(Path(installed_python).absolute()),"-I","-B","-m","packreceipt"],None))
    with tempfile.TemporaryDirectory() as d:
        root=Path(d);src=root/"original";dst=root/"delivered";src.mkdir();dst.mkdir()
        for name,value in [("中 文.txt",b"literal one"),("a=b.txt",b"literal two")]:
            (src/name).write_bytes(value);(dst/("tag="+name)).write_bytes(value)
        before=inventory(src);cases=[]
        for name,rule,expect in [("correct","prefix=tag=",0),("wrong-payload","prefix=tag=",1),("missing","prefix=tag=",1),("invalid-rule","prefix=/",2)]:
            if name=="wrong-payload":(dst/"tag=中 文.txt").write_bytes(b"literal bad")
            if name=="missing":(dst/"tag=a=b.txt").unlink()
            checkpoint=inventory(dst);results=[]
            for label,cmd,cwd in modes:
                r=subprocess.run(cmd+["literal-name-review",str(src),str(dst),"--rule",rule],cwd=cwd or root,capture_output=True,text=True)
                if r.returncode!=expect:raise AssertionError((label,name,r.returncode,r.stderr))
                result=json.loads(r.stdout) if r.returncode!=2 else None
                results.append((label,result))
                assert inventory(src)==before and inventory(dst)==checkpoint
            assert all(v==results[0][1] for _,v in results)
            cases.append({"case":name,"exit":expect,"receipt":results[0][1]})
    return {"modes":[x[0] for x in modes],"cases":cases,"inputs_unchanged":True}
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--zipapp",required=True);p.add_argument("--installed-python");a=p.parse_args()
    print(json.dumps(replay(a.zipapp,a.installed_python),ensure_ascii=True,indent=2))
