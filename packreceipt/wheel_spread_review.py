"""Exact regular-file destination projection when purelib and platlib coincide."""
from pathlib import PurePosixPath

def project(archive):
    """Project only after independent RECORD validation of this open archive."""
    names=[i.filename for i in archive.infolist() if not i.is_dir()]
    receipt,=[n for n in names if n.endswith(".dist-info/RECORD")]
    prefix=receipt.removesuffix(".dist-info/RECORD")
    if not prefix or "/" in prefix:raise ValueError("expected top-level dist-info")
    data=prefix+".data"
    targets={}
    excluded=0
    for source in sorted(names):
        parts=source.split("/")
        if parts[0].endswith(".data"):
            if parts[0]!=data or len(parts)<3:raise ValueError("unsupported wheel spread declaration")
            scheme=parts[1]
            if scheme in ("data","headers","scripts"):
                excluded+=1;continue
            if scheme not in ("purelib","platlib"):raise ValueError("unknown wheel spread scheme")
            dest="/".join(parts[2:])
        else:
            dest=source
        targets.setdefault(dest,[]).append(source)
    return targets,excluded

def conflicts(targets):
    overlaps=[{"destination":dest,"sources":sources} for dest,sources in sorted(targets.items()) if len(sources)>1]
    ancestry=[]
    for dest in sorted(targets):
        # Exact, case-sensitive logical paths. No installer policy inferred.
        for parent in PurePosixPath(dest).parents:
            key=parent.as_posix()
            if key in targets:
                ancestry.append({"file":key,"descendant":dest})
    return overlaps,ancestry

def review(archive,record):
    if not record["matched"]:
        return {"scope":"coinstalled_library_paths","matched":False,"record_matches":False}
    targets,excluded=project(archive)
    overlaps,ancestry=conflicts(targets)
    return {"scope":"coinstalled_library_paths","matched":not overlaps and not ancestry,
            "record_matches":True,"library_archive_files":sum(map(len,targets.values())),
            "distinct_projected_files":len(targets),"excluded_nonlibrary_files":excluded,
            "same_destination":overlaps,"file_ancestor_conflicts":ancestry}
