"""Real pip dry-run and uv compile with fictional local wheel metadata only."""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile
from packaging.version import Version
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from packreceipt.uv_version_profile import assess_suffix

PACKAGE="fixtureversion"
def wheel(root,version):
    stem=f"{PACKAGE}-{version}.dist-info"
    contents={
        f"{stem}/METADATA":f"Metadata-Version: 2.1\nName: {PACKAGE}\nVersion: {version}\n",
        f"{stem}/WHEEL":"Wheel-Version: 1.0\nGenerator: synthetic\nRoot-Is-Purelib: true\nTag: py3-none-any\n",
        "fixtureversion/marker.txt":"fictional metadata fixture\n"}
    entries=[]
    for name,text in contents.items():
        raw=text.encode("ascii");h=base64.urlsafe_b64encode(hashlib.sha256(raw).digest()).rstrip(b"=").decode()
        entries.append(f"{name},sha256={h},{len(raw)}\n")
    contents[f"{stem}/RECORD"]="".join(entries)+f"{stem}/RECORD,,\n"
    file=root/f"{PACKAGE}-{version}-py3-none-any.whl"
    with zipfile.ZipFile(file,"w") as z:
        for name,text in contents.items():
            info=zipfile.ZipInfo(name,date_time=(2020,1,1,0,0,0));z.writestr(info,text)
    return file

def run(uv):
    version_out=subprocess.run([uv,"--version"],capture_output=True,text=True,check=True).stdout.split()[1]
    rows={}
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        for kind in (".dev",".post","a","rc"):
            for number in ("0","18446744073709551613","18446744073709551614","18446744073709551615","18446744073709551616","2026122715251800000402"):
                v=f"0.1{kind}{number}";assert str(Version(v))==v
                folder=root/(kind.replace(".","")+"-"+number);folder.mkdir()
                file=wheel(folder,v);sha=hashlib.sha256(file.read_bytes()).hexdigest()
                report=folder/"pip.json";req=folder/"requirements.in";req.write_text(f"{PACKAGE}=={v}\n")
                env=dict(os.environ,PIP_DISABLE_PIP_VERSION_CHECK="1",PIP_NO_INDEX="1",UV_OFFLINE="1",UV_NO_CACHE="1",UV_NO_CONFIG="1")
                p=subprocess.run([sys.executable,"-m","pip","install","--dry-run","--ignore-installed","--no-index","--find-links",str(folder),
                                  "--only-binary",":all:","--no-deps","--report",str(report),f"{PACKAGE}=={v}"],capture_output=True,text=True,env=env)
                pip_match=False
                if p.returncode==0:
                    data=json.loads(report.read_text());record=data["install"][0]
                    pip_match=record["metadata"]["version"]==v and record["download_info"]["archive_info"]["hashes"]["sha256"]==sha
                if not pip_match:raise AssertionError((v,p.stdout,p.stderr))
                u=subprocess.run([uv,"pip","compile",str(req),"--no-index","--find-links",str(folder),"--only-binary",":all:","--offline","--no-cache","--generate-hashes","--no-annotate","--no-header"],capture_output=True,text=True,env=env)
                uv_match=False
                if u.returncode==0:
                    uv_match=f"{PACKAGE}=={v}" in u.stdout and "--hash=sha256:"+sha in u.stdout
                    if not uv_match:raise AssertionError((v,u.stdout,u.stderr))
                row=assess_suffix(v)
                rows[v]={"pip_exit":p.returncode,"pip_exact_wheel":pip_match,"uv_exit":u.returncode,"uv_exact_wheel":uv_match,
                         "preflight_outside":row["outside_observed_uv_suffix_limit"],"wheel_sha256":sha,
                         "parse_limit_error":u.returncode!=0 and "18446744073709551614" in u.stderr}
    return {"uv":version_out,"cases":rows}
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--uv",default="uv");a=p.parse_args()
    print(json.dumps(run(a.uv),sort_keys=True,indent=2))
