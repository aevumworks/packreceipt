"""Read-only compatibility replay of authored ZIP filename declarations."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from packreceipt.core import SCHEMA

ROOT=Path(__file__).resolve().parents[1]
# Original authored ZIP fixtures. One ordinary stored member with both
# directory records generated explicitly to avoid library-dependent writers.
import struct
from zlib import crc32


def fixture(name,utf8=False,alternate=None,*,placement="both",other_extra=b""):
    raw=name.encode("utf-8");payload=b"OK\n";flag=0x800 if utf8 else 0
    extra=other_extra
    if alternate is not None:
        field=struct.pack("<BI",1,crc32(raw))+alternate.encode("utf-8")
        extra+=struct.pack("<HH",0x7075,len(field))+field
    local_extra=extra if placement in ("both","local") else other_extra
    central_extra=extra if placement in ("both","central") else other_extra
    crc=crc32(payload)
    local=struct.pack("<I5H3I2H",0x04034b50,20,flag,0,0,33,crc,len(payload),len(payload),len(raw),len(local_extra))+raw+local_extra+payload
    central=struct.pack("<I6H3I5H2I",0x02014b50,20,20,flag,0,0,33,crc,len(payload),len(payload),
                        len(raw),len(central_extra),0,0,0,0,0)+raw+central_extra
    end=struct.pack("<I4H2IH",0x06054b50,0,0,1,1,len(central),len(local),0)
    return local+central+end


FIXTURES={
    "unicode_extra":fixture("docs/cafe.txt",alternate="docs/café.txt"),
    "central_only":fixture("docs/cafe.txt",alternate="docs/café.txt",placement="central"),
    "local_only":fixture("docs/cafe.txt",alternate="docs/café.txt",placement="local"),
    "same_alternate":fixture("docs/cafe.txt",alternate="docs/cafe.txt"),
    "direct_utf8":fixture("docs/café.txt",utf8=True),
    "utf8_with_timestamp":fixture("docs/café.txt",utf8=True,other_extra=bytes.fromhex("555405000100000000")),
    "plain_ascii":fixture("docs/cafe.txt"),
}
NAMES={"ascii":"docs/cafe.txt","unicode":"docs/café.txt"}
PAYLOAD=b"OK\n"


def replay():
    rows={}
    with TemporaryDirectory(prefix="zip-names-") as tmp:
        d=Path(tmp)
        for key,name in NAMES.items():
            manifest={"schema":SCHEMA,"algorithm":"sha256","label":key,
                      "files":[{"path":name,"size":len(PAYLOAD),"sha256":hashlib.sha256(PAYLOAD).hexdigest()}]}
            (d/(key+".json")).write_text(json.dumps(manifest),encoding="utf-8")
        for key,data in FIXTURES.items():
            f=d/(key+".zip");f.write_bytes(data)
            with ZipFile(f) as z:
                items=z.infolist();assert len(items)==1
                info=items[0];payload=z.read(info)
                row={"orig_filename":info.orig_filename,"filename":info.filename,
                     "utf8_flag":bool(info.flag_bits&0x800),"crc_payload_ok":payload==PAYLOAD and z.testzip() is None,
                     "archive_sha256":hashlib.sha256(data).hexdigest(),"review":{}}
            for policy in NAMES:
                proc=subprocess.run([sys.executable,"-B","-m","examples.zip_manifest_review",
                    str(d/(policy+".json")),str(f)],cwd=ROOT,capture_output=True,timeout=30,text=True,encoding="utf-8")
                assert proc.returncode in (0,1,2)
                row["review"][policy]={"exit":proc.returncode}
                if proc.returncode in (0,1):
                    r=json.loads(proc.stdout)
                    row["review"][policy].update(matched=r["matched"],members_hashed=r["members_hashed"],issues=r["issues"])
            assert f.read_bytes()==data and row["crc_payload_ok"]
            rows[key]=row
    # Unambiguous controls should match on every tested runtime.
    for fixture,policy,other in (("plain_ascii","ascii","unicode"),("direct_utf8","unicode","ascii"),("utf8_with_timestamp","unicode","ascii")):
        row=rows[fixture]
        assert row["orig_filename"]==row["filename"]==NAMES[policy]
        assert row["review"][policy]["exit"]==0 and row["review"][policy]["members_hashed"]==1
        assert row["review"][other]["exit"]==1 and row["review"][other]["members_hashed"]==0
    for key in ("unicode_extra","central_only","local_only","same_alternate"):
        assert all(v["exit"]==2 for v in rows[key]["review"].values()),rows[key]
    return {"python":platform.python_version(),"implementation":platform.python_implementation(),"rows":rows}


def main():
    p=argparse.ArgumentParser(description=__doc__);p.parse_args()
    print(json.dumps(replay(),sort_keys=True,indent=2,ensure_ascii=True))


if __name__=="__main__":main()
