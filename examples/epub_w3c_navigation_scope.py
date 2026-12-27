"""Replay only nine pinned public W3C navigation fixtures; no asset redistribution."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import tempfile
import zipfile

from examples.epub_navigation_review import compare as nav_compare, review as nav_review
from examples.epub_spine_review import compare as spine_compare, review as spine_review

ROSTER = Path(__file__).with_name("epub-w3c-navigation-sources.json")


def read_pinned(root, rows):
    result={}
    for row in rows:
        path=PurePosixPath(row["path"])
        if path.parts[:1]!=("tests",) or len(path.parts)<3 or any(p in ("..",".") for p in path.parts):
            raise ValueError("invalid retained source roster")
        local=root
        for part in path.parts:
            local=local/part
            if local.is_symlink():
                raise ValueError("linked fixture path")
        if not local.is_file() or local.stat().st_size!=row["size"]:
            raise ValueError("fixture size mismatch: "+str(path))
        data=local.read_bytes()
        if hashlib.sha256(data).hexdigest()!=row["sha256"]:
            raise ValueError("fixture digest mismatch: "+str(path))
        blob=hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()
        if blob!=row["git_blob"]:
            raise ValueError("fixture Git blob mismatch: "+str(path))
        result.setdefault(path.parts[1],{})["/".join(path.parts[2:])]=data
    return result


def archive(path, files):
    with zipfile.ZipFile(path,"w") as z:
        for name in ["mimetype",*sorted(n for n in files if n!="mimetype")]:
            info=zipfile.ZipInfo(name,(2020,1,1,0,0,0))
            info.compress_type=zipfile.ZIP_STORED if name=="mimetype" else zipfile.ZIP_DEFLATED
            z.writestr(info,files[name])


def assess(fn,path):
    try:
        r=fn(path)
        return {"available":True,"rows":len(r["toc"]) if isinstance(r,dict) else len(r)}
    except (ValueError,KeyError,RuntimeError) as exc:
        return {"available":False,"reason":str(exc)}


def replay(root):
    roster=json.loads(ROSTER.read_text(encoding="utf-8"))
    groups=read_pinned(root,roster["files"])
    result={}
    with tempfile.TemporaryDirectory(prefix="w3c-epub-nav-") as tmp:
        work=Path(tmp)
        for name,files in sorted(groups.items()):
            path=work/(name+".epub")
            archive(path,files)
            with zipfile.ZipFile(path) as z:
                assert z.testzip() is None and set(z.namelist())==set(files)
            result[name]={"spine":assess(spine_review,path),"navigation":assess(nav_review,path)}
        base=work/"nav-activation.epub"
        files=groups["nav-activation"]
        nav=files["EPUB/nav.xhtml"]
        a=b'href="content_001.xhtml"'; b=b'href="content_002.xhtml"'
        assert nav.count(a)==nav.count(b)==1
        swap=nav.replace(a,b'TEMP_URL').replace(b,a).replace(b'TEMP_URL',b)
        controls={}
        expected=nav_review(base)["toc"]
        for name,new in (("unchanged",nav),("swapped",swap),("missing_target",nav.replace(a,b'href="missing.xhtml"'))):
            path=work/(name+".epub")
            archive(path,{**files,"EPUB/nav.xhtml":new})
            with zipfile.ZipFile(path) as z:
                assert z.testzip() is None and set(z.namelist())==set(files)
                changed=sorted(n for n in files if z.read(n)!=files[n])
            try:
                receipt=nav_compare(base,path)
                code=int(not receipt["matched"])
                actual=receipt["candidate"]["toc"]
                labels_equal=[r["label"] for r in actual]==[r["label"] for r in expected]
                targets_reversed=[r["target"] for r in actual]==[r["target"] for r in reversed(expected)]
            except (ValueError,KeyError,RuntimeError):
                code=2
                labels_equal=targets_reversed=None
            controls[name]={"same_spine":spine_compare(base,path)["matched"],"changed_members":changed,
                            "nav_exit":code,"labels_equal":labels_equal,"targets_reversed":targets_reversed}
        assert controls["unchanged"]["nav_exit"]==0
        assert controls["swapped"]["nav_exit"]==1 and controls["swapped"]["labels_equal"] and controls["swapped"]["targets_reversed"]
        assert controls["missing_target"]["nav_exit"]==2
    assert groups==read_pinned(root,roster["files"])
    return {"source_revision":roster["revision"],"verified_files":len(roster["files"]),
            "verified_bytes":sum(x["size"] for x in roster["files"]),"source_unchanged":True,
            "samples":result,"locally_mutated_nav_activation":controls}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--w3c-root",type=Path,required=True)
    args=parser.parse_args()
    print(json.dumps(replay(args.w3c_root),indent=2,sort_keys=True))
