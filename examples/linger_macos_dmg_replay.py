"""Compare pinned official Linger DMG and update TAR selected executable/plist bytes."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tarfile

TAR_PIN="26d957561b544ad501a0921f63d1f02c0458419f663227080da8c98b45e827aa"
DMG_PIN="86a0a0e655bab3bc8021e4c34ec30b8d75ef7a3e69ea2f8565604a2cb0621c25"
TOOL_PIN="a1860fdf0d6ec395e0e277e5222e9aa488747db4aa5c87d1ec879a0916ba0b2f"
PREFIX="Linger 0.2.9/"
BUNDLES=("Linger.app",*("Linger.app/Contents/Frameworks/"+name+".app" for name in
          ("Linger Helper","Linger Helper (Renderer)","Linger Helper (GPU)","Linger Helper (Plugin)")))
MEMBERS=tuple(path for b in BUNDLES for path in
              (b+"/Contents/Info.plist",b+"/Contents/MacOS/"+b.rsplit("/",1)[-1][:-4]))
MAX_MEMBER=16*1024*1024


def sha(data):return hashlib.sha256(data).hexdigest()


def pinned(path,pin,limit):
    path=Path(path).resolve();d=hashlib.sha256();n=0
    with path.open("rb") as f:
        while chunk:=f.read(1024*1024):
            n+=len(chunk)
            if n>limit:raise ValueError("pinned input budget")
            d.update(chunk)
    if d.hexdigest()!=pin:raise ValueError("pinned input mismatch")
    return path


def tar_members(path,members):
    expected=set(members);result={};expanded=0;count=0
    with tarfile.open(path,"r|gz") as tar:
        for item in tar:
            count+=1;expanded+=item.size
            if count>100000 or expanded>4*1024**3:raise ValueError("tar inventory budget")
            if item.name not in expected:continue
            if item.name in result or not item.isfile() or not 0<=item.size<=MAX_MEMBER:
                raise ValueError("ambiguous or unsupported selected TAR member")
            with tar.extractfile(item) as stream:raw=stream.read(MAX_MEMBER+1)
            if len(raw)!=item.size:raise ValueError("TAR member length")
            result[item.name]=(len(raw),sha(raw))
    if result.keys()!=expected:raise ValueError("selected TAR member absent")
    return result


def listing_sizes(text,paths):
    result={};expected=set(paths)
    # 7-Zip's -slt formats the HFS file records with blank lines.
    for block in text.replace("\r\n","\n").split("\n\n"):
        fields={}
        for line in block.splitlines():
            if " = " not in line:continue
            k,v=line.split(" = ",1)
            if k in fields and fields.get("Path") in expected:raise ValueError("duplicate listing field")
            fields[k]=v
        path=fields.get("Path")
        if path not in expected:continue
        size=fields.get("Size","")
        if (path in result or fields.get("Folder")!="-" or not fields.get("Mode","").startswith("-")
                or fields.get("Alternate Stream")!="-" or not size.isascii() or not size.isdecimal() or len(size)>8
                or int(size)>MAX_MEMBER):
            raise ValueError("unsupported or ambiguous selected image member")
        result[path]=int(size)
    if result.keys()!=expected:raise ValueError("selected image member absent")
    return result


def replay(tar_path,dmg_path,tool):
    tar_path=pinned(tar_path,TAR_PIN,512*1024*1024)
    dmg_path=pinned(dmg_path,DMG_PIN,512*1024*1024)
    tool=pinned(tool,TOOL_PIN,8*1024*1024)
    expected=tar_members(tar_path,MEMBERS)
    listing=subprocess.run([str(tool),"l","-slt",str(dmg_path)],capture_output=True,check=True,timeout=45)
    if len(listing.stdout)>8*1024*1024:raise ValueError("image listing budget")
    sizes=listing_sizes(listing.stdout.decode("utf-8"),[PREFIX+p for p in MEMBERS])
    rows=[]
    for p in MEMBERS:
        image_path=PREFIX+p
        proc=subprocess.run([str(tool),"x","-so","-spd","-ssc",str(dmg_path),image_path],
                            capture_output=True,check=True,timeout=30)
        if len(proc.stdout)!=sizes[image_path]:raise ValueError("image member length")
        tar_size,tar_sha=expected[p];dmg_sha=sha(proc.stdout)
        rows.append({"member":p,"tar_size":tar_size,"dmg_size":len(proc.stdout),
                     "tar_sha256":tar_sha,"dmg_sha256":dmg_sha,
                     "matched":(tar_size,tar_sha)==(len(proc.stdout),dmg_sha)})
    return {"tar_sha256":TAR_PIN,"dmg_sha256":DMG_PIN,"sevenzip_binary_sha256":TOOL_PIN,
            "members":rows,"matched":all(r["matched"] for r in rows),"signature_verified":False}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("tar",type=Path);p.add_argument("dmg",type=Path);p.add_argument("sevenzip",type=Path);a=p.parse_args()
    try:r=replay(a.tar,a.dmg,a.sevenzip)
    except (ValueError,OSError,subprocess.SubprocessError,tarfile.TarError,EOFError,UnicodeError):
        p.exit(2,"selected DMG/TAR member evidence unavailable\n")
    print(json.dumps(r,sort_keys=True,indent=2));return int(not r["matched"])

if __name__=="__main__":raise SystemExit(main())
