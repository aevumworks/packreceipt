"""Install-free fictional delivery trial across six independent receipt groups."""
from contextlib import closing
import hashlib
import io
import json
from pathlib import Path
import struct
import sqlite3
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


def pack_glb(doc,data):
    j=json.dumps(doc).encode();j+=b" "*((-len(j))%4)
    return (struct.pack("<4sII",b"glTF",2,28+len(j)+len(data))+struct.pack("<II",len(j),0x4e4f534a)+j
            +struct.pack("<II",len(data),0x004e4942)+data)


def glb(winding):
    data=struct.pack("<9f3H",0,0,0,1,0,0,0,1,0,*winding)+b"\0\0"
    doc={"asset":{"version":"2.0"},"buffers":[{"byteLength":42}],
         "bufferViews":[{"buffer":0,"byteLength":36},{"buffer":0,"byteOffset":36,"byteLength":6}],
         "accessors":[{"bufferView":0,"componentType":5126,"count":3,"type":"VEC3","min":[0,0,0],"max":[1,1,0]},
                      {"bufferView":1,"componentType":5123,"count":3,"type":"SCALAR"}],
         "meshes":[{"primitives":[{"attributes":{"POSITION":0},"indices":1}]}],
         "nodes":[{"mesh":0}],"scenes":[{"nodes":[0]}],"scene":0}
    return pack_glb(doc,data)


def morph(override=None,baked=False):
    base=[0,0,0,1,0,0,0,1,0]
    delta=[0,0,1,0,0,0,0,0,0]
    data=struct.pack("<18f3H",*([x+y for x,y in zip(base,delta)] if baked else base),*delta,0,1,2)+b"\0\0"
    doc={"asset":{"version":"2.0"},"buffers":[{"byteLength":78}],
         "bufferViews":[{"buffer":0,"byteLength":36},{"buffer":0,"byteOffset":36,"byteLength":36},
                        {"buffer":0,"byteOffset":72,"byteLength":6}],
         "accessors":[{"bufferView":0,"componentType":5126,"count":3,"type":"VEC3",
                       "min":[0,0,0],"max":[1,1,int(baked)]},
                      {"bufferView":1,"componentType":5126,"count":3,"type":"VEC3","min":[0,0,0],"max":[0,0,1]},
                      {"bufferView":2,"componentType":5123,"count":3,"type":"SCALAR"}],
         "meshes":[{"primitives":[{"attributes":{"POSITION":0},"indices":2}]}],
         "nodes":[{"mesh":0}],"scenes":[{"nodes":[0]}],"scene":0}
    if not baked:
        doc["meshes"][0]["weights"]=[1]
        doc["meshes"][0]["primitives"][0]["targets"]=[{"POSITION":1}]
        if override is not None:doc["nodes"][0]["weights"]=[override]
    return pack_glb(doc,data)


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
    skipped={}
    with tempfile.TemporaryDirectory(prefix="packreceipt-try-") as tmp:
        base=Path(tmp)
        wheel=base/"wheel";wheel.mkdir();wrong=base/"wrong";wrong.mkdir()
        good=wheel/"fixture-1.0-py3-none-any.whl";bad=wrong/good.name
        record="fixture-1.0.dist-info/RECORD";metadata="fixture-1.0.dist-info/WHEEL"
        requirements="fixture-1.0.dist-info/METADATA"
        parts={"fixture/__init__.py":b"# fictional\n",metadata:b"Wheel-Version: 1.0\nRoot-Is-Purelib: true\nTag: py3-none-any\n",
               requirements:b"Metadata-Version: 2.4\nName: fixture\nVersion: 1.0\nRequires-Python: >=3.10\nRequires-Dist: fixture-dep==1.0\n\n",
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
        # Freeze the separate intentionally approved fixture's bytes before
        # creating the wrong-delivery variant. All checkers remain offline.
        approved_sha=hashlib.sha256(good.read_bytes()).hexdigest()
        dep_contract=base/"approved-dependencies.json"
        code,compiled=command("wheel-dependency-contract",good,"--require-approved-sha256",approved_sha,"--out",dep_contract)
        if code or compiled["approved_wheel_sha256"]!=approved_sha or compiled["requires_dist_count"]!=1:
            raise RuntimeError("approved dependency contract trial failed")
        wrong_dependency=base/"wrong-dependency";wrong_dependency.mkdir()
        dep_bad=wrong_dependency/good.name
        write_variant(dep_bad,{**parts,requirements:parts[requirements].replace(b"Requires-Dist: fixture-dep==1.0\n",b"")},record)
        for path,label,expected in [(good,"approved_dependencies",0),(dep_bad,"missing_dependency",1)]:
            code,r=command("wheel-review",path,"--require-universal","--dependency-contract",dep_contract,
                           "--require-dependency-contract-sha256",compiled["contract_sha256"])
            checks=r["checks"]
            if code!=expected or not checks["record"]["matched"] or not checks["compatibility"]["matched"] or checks["dependencies"]["matched"]!=(expected==0):
                raise RuntimeError("wheel dependency trial mismatch")
            result["wheel"].append({"case":label,"exit":code,"record_matches":True,"compatibility_matches":True,
                                    "dependency_contract_matches":checks["dependencies"]["matched"]})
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
        approved=base/"morph-approved.glb";approved.write_bytes(morph())
        wrong=base/"morph-wrong.glb";wrong.write_bytes(morph(override=0))
        baked=base/"morph-baked.glb";baked.write_bytes(morph(baked=True))
        pin=hashlib.sha256(approved.read_bytes()).hexdigest()
        result["morph_pose"]=[]
        for path,label,expected,same_bin in [(approved,"approved",0,True),
                (wrong,"wrong_default_override",1,True),(baked,"equivalent_baked_pose",0,False)]:
            code,r=command("gltf-triangle-review",approved,path,"--default-morph-pose",
                           "--require-approved-sha256",pin)
            if code!=expected or r["matched"]!=(expected==0) or (
                r["approved"]["bin_sha256"]==r["received"]["bin_sha256"])!=same_bin:
                raise RuntimeError("morph pose trial mismatch")
            result["morph_pose"].append({"case":label,"exit":code,"bin_matches":same_bin,
                                        "pose_matches":r["matched"]})
        if sqlite3.sqlite_version_info < (3,37,0):
            skipped["sqlite_fk"]="SQLite 3.37 or newer required"
        else:
            policy=base/"approved-fk.json"
            policy.write_text(json.dumps({"tables":{"parent":[],"child":[{
                "parent":"parent","columns":[["parent_id","id"]],
                "on_update":"NO ACTION","on_delete":"CASCADE"}]}}),encoding="utf8")
            pin=hashlib.sha256(policy.read_bytes()).hexdigest()
            result["sqlite_fk"]=[]
            for label,relation,child,expected in [("approved"," REFERENCES parent(id) ON DELETE CASCADE",17,0),
                    ("orphan"," REFERENCES parent(id) ON DELETE CASCADE",71,1),("missing_declaration","",17,1)]:
                path=base/(label+".db")
                with closing(sqlite3.connect(path)) as db:
                    db.execute("PRAGMA foreign_keys=OFF")
                    db.executescript("CREATE TABLE parent(id INTEGER PRIMARY KEY);"
                                     "CREATE TABLE child(parent_id INTEGER"+relation+");"
                                     "INSERT INTO parent VALUES(17);")
                    db.execute("INSERT INTO child VALUES(?)",(child,));db.commit()
                before=path.read_bytes()
                code,r=command("sqlite-fk-review",path,policy,"--require-contract-sha256",pin)
                if code!=expected or not r["integrity_ok"] or (
                    r["declared_relations_match"]!=(label!="missing_declaration")) or (
                    r["foreign_key_violations"]!=int(label=="orphan")) or path.read_bytes()!=before:
                    raise RuntimeError("SQLite trial mismatch")
                result["sqlite_fk"].append({"case":label,"exit":code,"integrity_ok":True,
                    "declarations_match":r["declared_relations_match"],"violations":r["foreign_key_violations"]})
    return {"trial_ok":True,"all_receipts_exercised":not skipped,
            "verdict_count":sum(map(len,result.values())),"skipped":skipped,"receipts":result}


if __name__=="__main__":
    print(json.dumps(trial(),indent=2,sort_keys=True))
