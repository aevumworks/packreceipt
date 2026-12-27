"""Native Pandoc EPUB navigation mutations with unchanged chapter body and spine."""
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import zipfile

from examples.epub_spine_review import compare as spine_compare

A = b"text/ch001.xhtml"
B = b"text/ch002.xhtml"


def run(*argv):
    return subprocess.check_output(argv, timeout=30)


def replay():
    with tempfile.TemporaryDirectory(prefix="epub-nav-") as tmp:
        root = Path(tmp)
        source = root / "source.md"
        source.write_text("# North\n\nNORTH_TOKEN\n\n# South\n\nSOUTH_TOKEN\n", encoding="utf-8")
        original = root / "original.epub"
        run("pandoc", "-f", "markdown", "-t", "epub3", "--split-level=1",
            "--metadata", "title=Chapter delivery", "-o", str(original), str(source))
        original_bytes = original.read_bytes()
        base_body = run("pandoc", "-f", "epub", "-t", "plain", str(original))
        def swap(data):
            assert A in data and B in data and b"TEMP_XHTML" not in data
            return data.replace(A,b"TEMP_XHTML").replace(B,A).replace(b"TEMP_XHTML",B)
        def add_fragment(data, fragment):
            assert A+b'"' in data
            return data.replace(A+b'"',A+b"#"+fragment+b'"')
        controls = {
            "correct": {},
            "modern_swapped": {"EPUB/nav.xhtml":swap},
            "legacy_swapped": {"EPUB/toc.ncx":swap},
            "both_swapped": {"EPUB/nav.xhtml":swap,"EPUB/toc.ncx":swap},
            "add_existing_fragment": {"EPUB/nav.xhtml":lambda p:add_fragment(p,b"north")},
            "missing_fragment": {"EPUB/nav.xhtml":lambda p:add_fragment(p,b"missing")},
        }
        results={}
        with zipfile.ZipFile(original) as z:
            base_hashes={n:hashlib.sha256(z.read(n)).hexdigest() for n in z.namelist()}
            assert b"NORTH_TOKEN" in z.read("EPUB/"+A.decode())
            assert b"SOUTH_TOKEN" in z.read("EPUB/"+B.decode())
            for name,changes in controls.items():
                path = root/(name+".epub")
                with zipfile.ZipFile(path,"w") as out:
                    for info in z.infolist():
                        payload=z.read(info)
                        out.writestr(copy.copy(info),changes[info.filename](payload) if info.filename in changes else payload)
                with zipfile.ZipFile(path) as out:
                    observed={n:hashlib.sha256(out.read(n)).hexdigest() for n in out.namelist()}
                    assert observed.keys()==base_hashes.keys()
                    crc=out.testzip() is None
                    changed=sorted(n for n in observed if observed[n]!=base_hashes[n])
                import sys
                proc=subprocess.run([sys.executable,"-B","-m","examples.epub_navigation_review",str(original),str(path)],
                                    capture_output=True,text=True,timeout=30)
                receipt=json.loads(proc.stdout)
                results[name]={"inventory_equal":True,"crc_ok":crc,"changed_members":changed,
                               "same_pandoc_plain_body":run("pandoc","-f","epub","-t","plain",str(path))==base_body,
                               "same_spine":spine_compare(original,path)["matched"],
                               "nav_exit":proc.returncode,"same_toc":receipt.get("same_toc"),
                               "same_ncx":receipt.get("same_ncx")}
        assert original.read_bytes()==original_bytes
        return {"pandoc":run("pandoc","--version").decode().splitlines()[0],
                "source_unchanged":True,"cases":results}


if __name__=="__main__":
    print(json.dumps(replay(),indent=2,sort_keys=True))
