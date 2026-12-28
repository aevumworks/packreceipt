"""Check explicit case-insensitive POSIX script destinations declared by a wheel."""
import configparser
from .wheel_entrypoint_review import NAME,TARGET


def review(archive,record):
    scope="declared_ascii_casefolded_posix_script_destinations"
    if not record["matched"]:
        return {"matched":False,"record_matches":False,"scope":scope,"destinations":None,"collisions":None}
    names=archive.namelist()
    rec,=[n for n in names if n.endswith(".dist-info/RECORD")]
    info=rec.rsplit("/",1)[0]
    if "/" in info or not info.endswith(".dist-info"):
        raise ValueError("root dist-info required")
    prefix=info[:-len(".dist-info")]+".data/scripts/"
    rows=[]
    def add(name,kind):
        if not NAME.fullmatch(name) or name.endswith("."):
            raise ValueError("unsupported script name")
        rows.append({"name":name,"source":kind})
    for name in names:
        if name.endswith("/"):continue
        parts=name.split("/")
        if len(parts)>2 and parts[0].endswith(".data") and parts[1]=="scripts":
            if not name.startswith(prefix) or len(parts)!=3:
                raise ValueError("unsupported script spread path")
            add(parts[2],"wheel_data_script")
    meta=[n for n in names if n.endswith(".dist-info/entry_points.txt")]
    if meta and meta!=[info+"/entry_points.txt"]:raise ValueError("ambiguous entry points")
    if meta:
        if archive.getinfo(meta[0]).file_size>128*1024:raise ValueError("entry point budget")
        raw=archive.read(meta[0]).decode("utf8")
        cfg=configparser.ConfigParser(interpolation=None,strict=True,delimiters=("=",),empty_lines_in_values=False)
        cfg.optionxform=str;cfg.read_string(raw)
        if cfg.defaults() or "[DEFAULT]" in raw:raise ValueError("default inheritance")
        for section in ("console_scripts","gui_scripts"):
            if cfg.has_section(section):
                for name,target in cfg[section].items():
                    if len(target)>512 or not TARGET.fullmatch(target):raise ValueError("unsupported entry point")
                    add(name,section)
    if len(rows)>512:raise ValueError("script inventory budget")
    groups={}
    for row in rows:groups.setdefault(row["name"].casefold(),[]).append(row)
    collisions=[{"destination":key,"declarations":sorted(items,key=lambda x:(x["name"],x["source"]))}
                for key,items in sorted(groups.items()) if len(items)>1]
    return {"matched":not collisions,"record_matches":True,"scope":scope,
            "destinations":len(groups),"declarations":len(rows),"collisions":collisions}
