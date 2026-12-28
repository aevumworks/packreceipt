"""Inspect XML microphone entitlement and purpose string in pinned thin Mach-O app archives."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import plistlib
import re
import struct
import tarfile

MAX_ARCHIVE=512*1024*1024
MAX_MEMBER=16*1024*1024
MAX_EXPANDED=4*1024**3
AUDIO="com.apple.security.device.audio-input"


def signature(raw):
    # Thin, little-endian 64-bit Mach-O only. This is a metadata reader,
    # not a code-signature verifier, ASN.1 decoder or Gatekeeper emulator.
    if len(raw)<32 or raw[:4]!=b"\xcf\xfa\xed\xfe":
        raise ValueError("unsupported Mach-O")
    _,cpu,_,_,ncmd,commands,_,_=struct.unpack_from("<8I",raw)
    if cpu not in (0x100000c,0x1000007) or ncmd>4096 or commands>len(raw)-32:
        raise ValueError("Mach-O command budget")
    cursor=32;location=None
    for _ in range(ncmd):
        if cursor+8>32+commands:raise ValueError("truncated load commands")
        cmd,size=struct.unpack_from("<2I",raw,cursor)
        if size<8 or size%8 or cursor+size>32+commands:raise ValueError("invalid load command")
        if cmd==0x1d:
            if location is not None or size!=16:raise ValueError("ambiguous signature command")
            location=struct.unpack_from("<2I",raw,cursor+8)
        cursor+=size
    if cursor!=32+commands or location is None:raise ValueError("signature command unavailable")
    offset,size=location
    if offset<cursor or size<12 or offset+size>len(raw):raise ValueError("signature range")
    blob=raw[offset:offset+size]
    magic,length,count=struct.unpack_from(">3I",blob)
    if magic!=0xfade0cc0 or not 12<=length<=len(blob) or count>64 or 12+8*count>length:
        raise ValueError("unsupported signature superblob")
    slots={}
    for i in range(count):
        slot,pos=struct.unpack_from(">2I",blob,12+i*8)
        if slot in slots or pos<12+8*count or pos+8>length:raise ValueError("ambiguous signature slot")
        mg,sz=struct.unpack_from(">2I",blob,pos)
        if sz<8 or pos+sz>length:raise ValueError("invalid signature slot")
        slots[slot]=(mg,blob[pos:pos+sz])
    if 0 not in slots or slots[0][0]!=0xfade0c02 or len(slots[0][1])<16:
        raise ValueError("primary CodeDirectory unavailable")
    flags=struct.unpack_from(">I",slots[0][1],12)[0]
    xml=slots.get(5);audio=None
    if xml is not None:
        if xml[0]!=0xfade7171:raise ValueError("wrong XML entitlement slot")
        parsed=plistlib.loads(xml[1][8:])
        if not isinstance(parsed,dict):raise ValueError("invalid entitlement plist")
        audio=parsed.get(AUDIO) is True
    return {"architecture":"arm64" if cpu==0x100000c else "x86_64",
            "primary_hardened_runtime":bool(flags&0x10000),
            "xml_entitlements_present":xml is not None,"der_entitlements_present":7 in slots,
            "xml_audio_input_true":audio}


def review(path,pin,bundles):
    if not re.fullmatch("[0-9a-f]{64}",pin) or not 1<=len(bundles)<=16 or len(set(bundles))!=len(bundles):
        raise ValueError("invalid approval or bundle roster")
    for bundle in bundles:
        p=PurePosixPath(bundle)
        if not bundle.endswith(".app") or p.is_absolute() or p.as_posix()!=bundle or any(x in (".","..") or "\\" in x for x in p.parts):
            raise ValueError("unsupported bundle path")
    selected={b:{} for b in bundles}
    with Path(path).open("rb") as f:
        digest=hashlib.sha256();n=0
        while chunk:=f.read(1024*1024):
            n+=len(chunk)
            if n>MAX_ARCHIVE:raise ValueError("archive byte budget")
            digest.update(chunk)
        if digest.hexdigest()!=pin:raise ValueError("archive digest mismatch")
        f.seek(0);expanded=0;count=0;selected_bytes=0
        with tarfile.open(fileobj=f,mode="r|gz") as tar:
            for m in tar:
                count+=1;expanded+=m.size
                if count>100000 or expanded>MAX_EXPANDED:raise ValueError("archive inventory budget")
                for b,items in selected.items():
                    prefix=b+"/Contents/"
                    if not m.name.startswith(prefix):continue
                    suffix=m.name[len(prefix):]
                    is_executable=suffix.startswith("MacOS/") and len(suffix.split("/"))==2
                    if suffix!="Info.plist" and not is_executable:continue
                    if suffix in items or not m.isfile() or m.size>MAX_MEMBER or len(items)>=8:
                        raise ValueError("unsupported selected member")
                    selected_bytes+=m.size
                    if selected_bytes>64*1024*1024:raise ValueError("selected bytes budget")
                    with tar.extractfile(m) as stream:
                        raw=stream.read(MAX_MEMBER+1)
                    if len(raw)!=m.size:raise ValueError("selected member length")
                    items[suffix]=raw
    results=[]
    for b,items in selected.items():
        info=plistlib.loads(items["Info.plist"]);name=info.get("CFBundleExecutable")
        if not isinstance(name,str) or not name or "/" in name or "\\" in name:
            raise ValueError("invalid executable name")
        exe=items["MacOS/"+name]
        purpose=info.get("NSMicrophoneUsageDescription")
        results.append({"bundle":b,"bundle_id":info.get("CFBundleIdentifier"),
                        "purpose_string_present":isinstance(purpose,str) and bool(purpose.strip()),
                        "executable_sha256":hashlib.sha256(exe).hexdigest(),**signature(exe)})
    return {"archive_sha256":pin,"bundles":results,"signature_verified":False}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive",type=Path);p.add_argument("--require-archive-sha256",required=True)
    p.add_argument("--bundle",action="append",required=True);a=p.parse_args()
    try:r=review(a.archive,a.require_archive_sha256,a.bundle)
    except (OSError,ValueError,KeyError,TypeError,struct.error,tarfile.TarError,plistlib.InvalidFileException,EOFError,OverflowError):
        p.exit(2,"selected Mach-O metadata unavailable\n")
    print(json.dumps(r,sort_keys=True,indent=2))

if __name__=="__main__":main()
