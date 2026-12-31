"""Inspect declared Windows executable version resources without execution.

Only use trusted, byte-pinned producer artifacts. The parser is not a
malware scanner, signature verifier, or complete PE-format validator.
"""
import argparse
import hashlib
import json
from pathlib import Path

MAX_BYTES=64*1024*1024

def _quad(ms,ls):
    return [ms>>16,ms&65535,ls>>16,ls&65535]

def inspect(data):
    import pefile
    p=pefile.PE(data=data,fast_load=True)
    try:
        index=pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_RESOURCE"]
        directories=p.OPTIONAL_HEADER.DATA_DIRECTORY
        if len(directories)<=index:
            return {"version_resource_present":False,"fixed_versions":[],"strings":[]}
        d=directories[index]
        if not d.VirtualAddress and not d.Size:
            return {"version_resource_present":False,"fixed_versions":[],"strings":[]}
        if not d.VirtualAddress or not d.Size:
            raise ValueError("incomplete resource directory")
        p.parse_data_directories(directories=[index])
        if not hasattr(p,"DIRECTORY_ENTRY_RESOURCE"):
            raise ValueError("resource directory unavailable")
        found=[entry for entry in p.DIRECTORY_ENTRY_RESOURCE.entries if entry.id==16]
        if not found:
            return {"version_resource_present":False,"fixed_versions":[],"strings":[]}
        fixed=[]
        for info in getattr(p,"VS_FIXEDFILEINFO",[]):
            if info.Signature!=0xFEEF04BD:
                raise ValueError("unknown fixed version structure")
            fixed.append({"file":_quad(info.FileVersionMS,info.FileVersionLS),
                          "product":_quad(info.ProductVersionMS,info.ProductVersionLS)})
        if not fixed:
            raise ValueError("declared fixed version resource unavailable")
        strings=[]
        for block in getattr(p,"FileInfo",[]):
            for info in block:
                for table in getattr(info,"StringTable",[]):
                    entries=table.entries
                    record={}
                    for key in (b"ProductName",b"ProductVersion",b"FileVersion"):
                        if key in entries:
                            record[key.decode("ascii")]=entries[key].decode("utf-8","strict")
                    strings.append(record)
        return {"version_resource_present":True,"fixed_versions":fixed,"strings":strings}
    finally:
        p.close()

def _version_tuple(value):
    if value is None:
        return None
    if isinstance(value,str):
        parts=value.split(".")
        if len(parts)!=4 or any(not x.isascii() or not x.isdecimal() or len(x)>5 for x in parts):
            raise ValueError("four literal version components required")
        value=[int(x) for x in parts]
    if type(value) not in (tuple,list) or len(value)!=4 or any(type(x) is not int or not 0<=x<=65535 for x in value):
        raise ValueError("four unsigned 16-bit version components required")
    return list(value)

def review(path,approved_sha256,expected_product_name=None,expected_product_version=None,expected_fixed_file_version=None):
    try:
        import pefile
    except ImportError:
        return {"status":"unavailable"}
    try:
        with Path(path).open("rb") as f:data=f.read(MAX_BYTES+1)
        if len(data)>MAX_BYTES or hashlib.sha256(data).hexdigest()!=approved_sha256:
            raise ValueError("approved binary mismatch or size")
        wanted_fixed=_version_tuple(expected_fixed_file_version)
        receipt=inspect(data)
        matched=receipt["version_resource_present"]
        if wanted_fixed is not None:
            matched=matched and all(x["file"]==wanted_fixed for x in receipt["fixed_versions"])
        for key,wanted in (("ProductName",expected_product_name),("ProductVersion",expected_product_version)):
            if wanted is not None:
                matched=matched and bool(receipt["strings"]) and all(t.get(key)==wanted for t in receipt["strings"])
        return {"status":"match" if matched else "different","source_sha256":approved_sha256,**receipt}
    except (OSError,ValueError,UnicodeError,pefile.PEFormatError,RecursionError,OverflowError):
        return {"status":"unavailable"}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("file");p.add_argument("--approved-sha256",required=True)
    p.add_argument("--expected-product-name");p.add_argument("--expected-product-version")
    p.add_argument("--expected-fixed-file-version",help="four decimal components, independently approved")
    a=p.parse_args()
    r=review(a.file,a.approved_sha256,a.expected_product_name,a.expected_product_version,a.expected_fixed_file_version)
    print(json.dumps(r,sort_keys=True))
    return {"match":0,"different":1,"unavailable":2}[r["status"]]

if __name__=="__main__":
    raise SystemExit(main())
