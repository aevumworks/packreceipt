"""One no-dependency local trial for folder, wheel, npm and GLB receipt commands."""
import hashlib
import io
import json
from pathlib import Path
import struct
import subprocess
import sys
import tarfile
import tempfile

from .wheel_tag_replay import write_variant

ROOT=Path(__file__).resolve().parents[1]


def command(*args):
    result=subprocess.run([sys.executable,"-S","-B","-m","packreceipt",*map(str,args)],
                          cwd=ROOT,check=False,capture_output=True,timeout=30)
    if result.returncode not in (0,1) or not result.stdout:
        raise RuntimeError("actual PackReceipt command unavailable")
    return result.returncode,json.loads(result.stdout)


def glb(winding):
    data=struct.pack("<9f3H",0,0,0,1,0,0,0,1,0,*winding)+b"\0\0"
    doc={"asset":{"version":"2.0"},"buffers":[{"byteLength":42}],
         "bufferViews":[{"buffer":0,"byteLength":36},{"buffer":0,"byteOffset":36,"byteLength":6}],
         "accessors":[{"bufferView":0,"componentType":5126,"count":3,"type":"VEC3","min":[0,0,0],"max":[1,1,0]},
                      {"bufferView":1,"componentType":5123,"count":3,"type":"SCALAR"}],
         "meshes":[{"primitives":[{"attributes":{"POSITION":0},"indices":1}]}],
         "nodes":[{"mesh":0}],"scenes":[{"nodes":[0]}],"scene":0}
    j=json.dumps(doc).encode();j+=b" "*((-len(j))%4)
    return (struct.pack("<4sII",b"glTF",2,28+len(j)+len(data))+struct.pack("<II",len(j),0x4e4f534a)+j
            +struct.pack("<II",len(data),0x004e4942)+data)


def tar_package(path,selected):
    files={"package/package.json":json.dumps({"name":"fixture","exports":{"require":selected}}).encode(),
           "package/index.cjs":b"module.exports=17;\n","package/alternate.cjs":b"module.exports=71;\n"}
    with tarfile.open(path,"w:gz") as ar:
        for name,data in files.items():
            m=tarfile.TarInfo(name);m.size=len(data);ar.addfile(m,io.BytesIO(data))


def trial():
    code,folder=command("demo")
    if code or not folder["demo_ok"]:
        raise RuntimeError("folder demo failed")
    result={"folder":[{"case":c["case"],"exit":c["exit"],"matched":c["exit"]==0} for c in folder["cases"]]}
    with tempfile.TemporaryDirectory(prefix="packreceipt-try-") as tmp:
        base=Path(tmp)
        wheel=base/"wheel";wheel.mkdir();wrong=base/"wrong";wrong.mkdir()
        good=wheel/"fixture-1.0-py3-none-any.whl";bad=wrong/good.name
        record="fixture-1.0.dist-info/RECORD";metadata="fixture-1.0.dist-info/WHEEL"
        parts={"fixture/__init__.py":b"# fictional\n",metadata:b"Wheel-Version: 1.0\nRoot-Is-Purelib: true\nTag: py3-none-any\n",
               record:b""}
        write_variant(good,parts,record)
        write_variant(bad,{**parts,metadata:parts[metadata].replace(b"py3-none-any",b"cp39-cp39-win_amd64")},record)
        result["wheel"]=[]
        for path,label,expected in [(good,"approved",0),(bad,"wrong_compatibility",1)]:
            code,r=command("wheel-review",path,"--require-universal")
            if code!=expected or not r["checks"]["record"]["matched"]:
                raise RuntimeError("wheel trial mismatch")
            result["wheel"].append({"case":label,"exit":code,"record_matches":r["checks"]["record"]["matched"],
                                    "compatibility_matches":r["checks"]["compatibility"]["matched"]})
        npm_good=base/"approved.tgz";npm_bad=base/"wrong.tgz"
        tar_package(npm_good,"./index.cjs");tar_package(npm_bad,"./alternate.cjs")
        contract=base/"approved.json"
        contract.write_text(json.dumps({"package":"fixture","targets":[{"subpath":".","mode":"require",
                           "path":"index.cjs","sha256":hashlib.sha256(b"module.exports=17;\n").hexdigest()}]}),encoding="utf8")
        pin=hashlib.sha256(contract.read_bytes()).hexdigest()
        result["npm"]=[]
        for path,label,expected in [(npm_good,"approved",0),(npm_bad,"wrong_existing_target",1)]:
            code,r=command("npm-export-review",path,contract,"--require-contract-sha256",pin)
            if code!=expected or not r["targets"][0]["present"]:
                raise RuntimeError("npm trial mismatch")
            result["npm"].append({"case":label,"exit":code,"target_present":r["targets"][0]["present"],
                                  "binding_matches":r["targets"][0]["path_matches"]})
        a=base/"approved.glb";b=base/"wrong.glb"
        a.write_bytes(glb((0,1,2)));b.write_bytes(glb((0,2,1)))
        result["glb"]=[]
        for path,label,expected in [(a,"approved",0),(b,"flipped_winding",1)]:
            code,r=command("gltf-triangle-review",a,path)
            if code!=expected or r["approved"]["bounds"]!=r["received"]["bounds"]:
                raise RuntimeError("GLB trial mismatch")
            result["glb"].append({"case":label,"exit":code,"bounds_match":True,"sequence_matches":r["matched"]})
    return {"trial_ok":True,"receipts":result}


if __name__=="__main__":
    print(json.dumps(trial(),indent=2,sort_keys=True))
