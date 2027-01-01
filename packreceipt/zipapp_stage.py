"""Create a new explicitly named zipapp from an approved file roster, without running it."""
import argparse,hashlib,json,os,stat,tempfile,zipapp
from pathlib import Path
from zipfile import ZipFile,BadZipFile
from .core import scan,validate_manifest,validate_path,is_link,unique_json_object
from .portability import portability,windows_names
from .zipapp_name_receipt import parse as name_plan

MAX_BYTES=32*1024*1024
MAX_FILES=1000

def sha(data):return hashlib.sha256(data).hexdigest()

def roster(manifest):
    validate_manifest(manifest)
    files=manifest["files"]
    if not 1<=len(files)<=MAX_FILES or sum(x["size"] for x in files)>MAX_BYTES:
        raise ValueError("bounded approved source")
    if portability(manifest)["collision_groups"] or windows_names(manifest)["review_count"]:
        raise ValueError("ambiguous or nonportable manifest names")
    return {x["path"]:(x["size"],x["sha256"]) for x in files}

def archive_roster(path,expected):
    if path.stat().st_size>64*1024*1024:raise ValueError("archive extent")
    result={};seen=set();parents=set()
    for name in expected:
        parent=Path(name).parent
        while parent.as_posix()!=".":
            parents.add(parent.as_posix()+"/");parent=parent.parent
    with ZipFile(path) as z:
        infos=z.infolist()
        if len(infos)>10000:raise ValueError("member count")
        for info in infos:
            name=info.filename
            if name in seen:raise ValueError("duplicate archive entry")
            seen.add(name)
            if info.is_dir():
                if name not in parents:raise ValueError("unexpected directory")
                continue
            validate_path(name)
            if name not in expected or info.file_size!=expected[name][0]:raise ValueError("unexpected member or size")
            with z.open(info) as f:raw=f.read(expected[name][0]+1)
            result[name]=(len(raw),sha(raw))
    if result!=expected:raise ValueError("archive roster differs")
    return result

def publish(source,output_dir,manifest):
    expected=roster(manifest)
    if "__main__.py" not in expected:raise ValueError("explicit entrypoint required")
    source=Path(source).absolute();output_dir=Path(output_dir).absolute()
    for root in (source,output_dir):
        if any(is_link(p.lstat()) for p in (root,*root.parents)) or not root.is_dir():
            raise ValueError("ordinary unlinked trusted directory")
    source=source.resolve();output_dir=output_dir.resolve()
    if output_dir.is_relative_to(source):raise ValueError("output must be outside source")
    name=source.name
    targets=name_plan([{"name":name,"main_sha256":expected["__main__.py"][1]}])
    target_name=next(iter(targets))
    output_manifest={"schema":"packreceipt.manifest.v1","algorithm":"sha256","label":"zipapp output","files":[{"path":target_name,"size":0,"sha256":"0"*64}]}
    if windows_names(output_manifest)["review_count"]:raise ValueError("nonportable archive name")
    dest=output_dir/target_name
    if dest.exists() or dest.is_symlink():raise FileExistsError("destination exists")
    if roster(scan(source))!=expected:raise ValueError("approved source differs")
    with tempfile.TemporaryDirectory(prefix=".zipapp-stage-",dir=output_dir) as tmp:
        stage=Path(tmp);src=stage/"source";src.mkdir()
        for name,(size,digest) in expected.items():
            original=source/name
            if is_link(original.lstat()) or not stat.S_ISREG(original.lstat().st_mode):
                raise ValueError("ordinary source file required")
            with original.open("rb") as f:raw=f.read(size+1)
            if len(raw)!=size or sha(raw)!=digest:raise ValueError("source payload differs")
            target=src/name;target.parent.mkdir(parents=True,exist_ok=True)
            with target.open("xb") as f:f.write(raw)
        app=stage/"archive.pyz"
        zipapp.create_archive(src,target=app)
        archive_roster(app,expected)
        if roster(scan(source))!=expected:raise ValueError("source changed during build")
        with app.open("rb") as f:artifact_hash=sha(f.read(64*1024*1024+1))
        os.link(app,dest)
    return {"published":True,"target":dest.name,"files":len(expected),"sha256":artifact_hash}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source",type=Path);p.add_argument("output_dir",type=Path);p.add_argument("approved_manifest",type=Path)
    p.add_argument("--require-manifest-sha256",required=True);a=p.parse_args()
    try:
        with a.approved_manifest.open("rb") as f:raw=f.read(1024*1024+1)
        if len(raw)>1024*1024 or sha(raw)!=a.require_manifest_sha256:raise ValueError("manifest digest")
        manifest=json.loads(raw,object_pairs_hook=unique_json_object)
        result=publish(a.source,a.output_dir,manifest)
    except (OSError,ValueError,TypeError,RecursionError,BadZipFile,zipapp.ZipAppError):
        print(json.dumps({"published":False,"status":"unavailable"}));return 2
    print(json.dumps(result,sort_keys=True));return 0
if __name__=="__main__":raise SystemExit(main())
