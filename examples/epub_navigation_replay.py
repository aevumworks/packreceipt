"""Native Pandoc EPUB navigation mutations with unchanged chapter body and spine."""
import copy
import hashlib
import json
import re
from pathlib import Path
import subprocess
import tempfile
import zipfile

from examples.epub_spine_review import compare as spine_compare

A = b"text/ch001.xhtml"
B = b"text/ch002.xhtml"

# Pandoc releases differ: a chapter target may include its heading fragment.
# Swap the complete target (path + existing fragment), not just its filename.
TARGET = re.compile(rb"""(?P<attr>href|src)=(?P<q>["'])(?P<path>text/ch00[12]\.xhtml)(?P<frag>#[^"']*)?(?P=q)""")


def targets(data):
    found = list(TARGET.finditer(data))
    assert len(found) == 2 and {m.group("path") for m in found} == {A, B}
    return {m.group("path"):m.group("path")+(m.group("frag") or b"") for m in found}


def replace_targets(data, mapping):
    def replace(m):
        path=m.group("path")
        return m.group("attr")+b"="+m.group("q")+mapping.get(path,path+(m.group("frag") or b""))+m.group("q")
    return TARGET.sub(replace,data)


def swap(data):
    original=targets(data)
    return replace_targets(data,{A:original[B],B:original[A]})


def add_fragment(data, fragment):
    original=targets(data)
    changed=A+b"#"+fragment
    assert original[A]!=changed
    return replace_targets(data,{A:changed})


def run(*argv):
    return subprocess.check_output(argv, timeout=30)


def replay():
    with tempfile.TemporaryDirectory(prefix="epub-nav-") as tmp:
        root = Path(tmp)
        source = root / "source.md"
        source.write_text("# North\n\nNORTH_TOKEN\n\n[North detail]{#north-alt}\n\n# South\n\nSOUTH_TOKEN\n", encoding="utf-8")
        original = root / "original.epub"
        run("pandoc", "-f", "markdown", "-t", "epub3", "--split-level=1",
            "--metadata", "title=Chapter delivery", "-o", str(original), str(source))
        original_bytes = original.read_bytes()
        base_body = run("pandoc", "-f", "epub", "-t", "plain", str(original))
        controls = {
            "correct": {},
            "modern_swapped": {"EPUB/nav.xhtml":swap},
            "legacy_swapped": {"EPUB/toc.ncx":swap},
            "both_swapped": {"EPUB/nav.xhtml":swap,"EPUB/toc.ncx":swap},
            "add_existing_fragment": {"EPUB/nav.xhtml":lambda p:add_fragment(p,b"north-alt")},
            "missing_fragment": {"EPUB/nav.xhtml":lambda p:add_fragment(p,b"missing")},
        }
        results={}
        with zipfile.ZipFile(original) as z:
            base_hashes={n:hashlib.sha256(z.read(n)).hexdigest() for n in z.namelist()}
            assert b"NORTH_TOKEN" in z.read("EPUB/"+A.decode())
            assert b'id="north-alt"' in z.read("EPUB/"+A.decode())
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
