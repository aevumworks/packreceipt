"""Package actual native replay outputs, not simulated binary fixtures."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile,ZipInfo,ZIP_DEFLATED

ROOT=Path(__file__).resolve().parent
def encoded(obj):return (json.dumps(obj,ensure_ascii=True,sort_keys=True,indent=2)+"\n").encode("ascii")

def build(visibility,origins,output):
    scripts=("glb_mesh_roster_review.py","glb_origin_review.py","glb_delivery_demo.py")
    files={name:(ROOT/name).read_bytes() for name in scripts}
    files["LICENSE"]=(ROOT.parent/"LICENSE").read_bytes()
    files["approved-roster.json"]=encoded(["both","render_only","collection_render_only"])
    files["approved-origins.json"]=encoded({"left":[2,0,0],"right":[8,0,0]})
    cases=[]
    for name,root,observed,case_id,contract in (
        ("scope",visibility,"blender-glb-visibility-observed.json","policy","roster"),
        ("origin",origins,"blender-glb-origins-observed.json","case","origins"),
    ):
        recorded=json.loads((ROOT/observed).read_bytes())
        if recorded["blender"]!="4.3.2":raise ValueError("unexpected recorded exporter")
        for c in recorded["cases"]:
            artifact=name+"-"+c[case_id]+".glb"
            files[artifact]=(root/(c[case_id]+".glb")).read_bytes()
            if contract=="roster":
                report=c["render_contract"];code=int(not report["accepted"])
            else:
                report=c["receipt"];code=c["code"]
            cases.append(dict(artifact=artifact,contract=contract,approved="approved-"+contract+".json",report=report,exit=code))
    files["README.txt"]=b"""GLB delivery receipt demo (Python 3.10+, standard library only).
Extract, then run: python -I -S glb_delivery_demo.py
Nine real native Blender 4.3.2 GLBs of original cubes, not renderer mocks.
Four exports compare viewport/renderable mesh-node identities;
five compare exact declared origins in static translation-only trees.
Expected codes: scope 1,1,0,1; origin 0,1,0,1,2.
Code 2 on rotation means unsupported, not incorrect geometry.
No Blender, browser, GPU, models or network needed for this replay.
The manifest pins these actual GLB bytes; native export bytes may vary.
The tools do not validate meshes, textures, full glTF or rendered pixels.
"""
    files["manifest.json"]=encoded(dict(blender="4.3.2",cases=cases,
        sha256={name:hashlib.sha256(data).hexdigest() for name,data in sorted(files.items())}))
    with ZipFile(output,"w",compression=ZIP_DEFLATED,compresslevel=9) as z:
        for name,data in sorted(files.items()):
            info=ZipInfo(name,date_time=(1980,1,1,0,0,0));info.compress_type=ZIP_DEFLATED
            info.external_attr=0o100644<<16
            z.writestr(info,data,compress_type=ZIP_DEFLATED,compresslevel=9)

if __name__=="__main__":build(*(Path(x) for x in sys.argv[1:]))
