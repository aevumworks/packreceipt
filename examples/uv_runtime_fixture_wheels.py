from pathlib import Path
import zipfile,hashlib,base64,csv,io
def wheel(root,name,mod,version="1.0"):
    norm=name.replace("-","_"); di=f"{norm}-{version}.dist-info"
    files={f"{mod}/__init__.py":b'VALUE = "local invented fixture"\n',f"{di}/METADATA":f"Metadata-Version: 2.1\nName: {name}\nVersion: {version}\n".encode(),f"{di}/WHEEL":b"Wheel-Version: 1.0\nGenerator: local-trial\nRoot-Is-Purelib: true\nTag: py3-none-any\n",f"{di}/top_level.txt":(mod+"\n").encode()}
    o=io.StringIO();w=csv.writer(o,lineterminator="\n")
    for p,v in files.items():
        w.writerow([p,"sha256="+base64.urlsafe_b64encode(hashlib.sha256(v).digest()).decode().rstrip("="),len(v)])
    w.writerow([f"{di}/RECORD","",""]);files[f"{di}/RECORD"]=o.getvalue().encode()
    path=root/f"{norm}-{version}-py3-none-any.whl"
    with zipfile.ZipFile(path,"w") as z:
        for p,v in files.items():
            i=zipfile.ZipInfo(p,(2024,1,1,0,0,0));z.writestr(i,v)
    return path
if __name__=="__main__":
    root=Path("lab");root.mkdir(exist_ok=True)
    for name,mod in [("dot-fixture-alpha","fixture_alpha"),("dot-fixture-beta","fixture_beta")]:wheel(root,name,mod)
