"""Bounded ELF64 little-endian machine header check; no importing or loading."""
import re
import struct

MACHINES={"x86_64":62,"aarch64":183}
SHARED=re.compile(r"\.so(?:\.[0-9]+)*\Z")

def inspect_header(prefix):
    if len(prefix)<64 or prefix[:4]!=b"\x7fELF":raise ValueError("incomplete ELF header")
    if prefix[4:7]!=b"\x02\x01\x01" or struct.unpack_from("<I",prefix,20)[0]!=1 or struct.unpack_from("<H",prefix,52)[0]!=64:
        raise ValueError("unsupported ELF class, byte order, version, or header size")
    return struct.unpack_from("<H",prefix,18)[0]

def review(archive,record,compatibility,expected):
    if expected not in MACHINES:raise ValueError("unsupported requested machine")
    result={"scope":"ELF64 little-endian machine header only","expected":expected,"elf_members":[],"issues":[]}
    if not record["matched"] or not compatibility["matched"]:
        result.update(matched=False,issues=[{"status":"record_or_tags_unmatched"}]);return result
    platform=[t.rsplit("-",1)[1] for t in compatibility["filename_tags"]]
    valid=all(p=="linux_"+expected or re.fullmatch(r"(?:manylinux(?:1|2010|2014|_[0-9]+_[0-9]+)|musllinux_[0-9]+_[0-9]+)_"+expected,p) for p in platform)
    if not valid:result["issues"].append({"status":"platform_not_requested_machine"})
    for info in archive.infolist():
        if info.is_dir():continue
        with archive.open(info) as stream:prefix=stream.read(64)
        if prefix.startswith(b"\x7fELF"):
            machine=inspect_header(prefix)
            result["elf_members"].append({"path":info.filename,"machine":machine})
            if machine!=MACHINES[expected]:result["issues"].append({"path":info.filename,"status":"wrong_machine"})
        elif SHARED.search(info.filename):
            result["issues"].append({"path":info.filename,"status":"shared_object_not_elf"})
    if not result["elf_members"]:result["issues"].append({"status":"no_elf_members"})
    result["matched"]=not result["issues"]
    return result
