"""Compare ordered local EPUB 3 spine declarations in two trusted small archives."""
import argparse
import json
from pathlib import Path, PurePosixPath
import re
import unicodedata
import zipfile
import zlib
from xml.etree import ElementTree as ET

OPF = "{http://www.idpf.org/2007/opf}"
CONTAINER = "{urn:oasis:names:tc:opendocument:xmlns:container}"
MAX_XML = 2 * 1024 * 1024
MAX_ZIP = 64 * 1024 * 1024

def relative(value):
    # Deliberately narrow: no URI escapes, queries, fragments, schemes,
    # absolute paths, backslashes, traversal or ambiguous ZIP separators.
    if not value or re.search(r"[%?#:\\\x00-\x20]", value) or any(unicodedata.category(c).startswith("C") for c in value):
        raise ValueError("unsupported resource URI")
    if any(p in ("", ".", "..") for p in value.split("/")):
        raise ValueError("unsupported resource path")
    return value

def parse_xml(archive, name, *, allow_html_doctype=False):
    info = archive.getinfo(name)
    if info.file_size > MAX_XML or info.flag_bits & 1:
        raise ValueError("XML member unavailable within review budget")
    data = archive.read(info).decode("utf-8-sig")
    # EPUB XHTML may start with the simple HTML doctype; no subset,
    # external identifier, or other declaration is accepted.
    if allow_html_doctype:
        data = re.sub(r"^(\s*(?:<\?xml[^?]*\?>\s*)?)<!DOCTYPE html>", r"\1", data, count=1)
    if "\x00" in data or "<!DOCTYPE" in data.upper() or "<!ENTITY" in data.upper():
        raise ValueError("unsupported XML declaration")
    declaration = re.match(r"^<\?xml\s+[^?]*encoding\s*=\s*(['\"])([^'\"]+)\1", data)
    if declaration and declaration.group(2).lower() not in ("utf-8", "utf8"):
        raise ValueError("unsupported XML encoding declaration")
    doc=ET.fromstring(data)
    if any('{http://www.w3.org/XML/1998/namespace}base' in node.attrib for node in doc.iter()):
        raise ValueError('unsupported xml:base')
    return doc

def one(doc, tag):
    found = doc.findall(tag)
    if len(found) != 1:
        raise ValueError("missing or ambiguous declaration")
    return found[0]

def review(path):
    with Path(path).open('rb') as stream:
        if stream.seek(0,2)>MAX_ZIP:
            raise ValueError("archive exceeds review budget")
        stream.seek(0)
        with zipfile.ZipFile(stream) as archive:
            members=archive.infolist()
            names={i.filename for i in members}
            if len(members)>100_000 or len(names)!=len(members) or any(i.orig_filename != i.filename for i in members):
                raise ValueError("too many or ambiguous members")
            container=parse_xml(archive, "META-INF/container.xml")
            if container.tag!=CONTAINER+"container":
                raise ValueError("not an EPUB container")
            rootfile=one(one(container,CONTAINER+"rootfiles"),CONTAINER+"rootfile")
            opf=relative(rootfile.get("full-path"))
            if rootfile.get("media-type")!="application/oebps-package+xml":
                raise ValueError("unsupported root media type")
            doc=parse_xml(archive,opf)
            if doc.tag!=OPF+"package" or doc.get("version")!="3.0":
                raise ValueError("only EPUB 3.0 package declarations supported")
            manifest=one(doc,OPF+"manifest")
            spine=one(doc,OPF+"spine")
            byid={}
            for item in manifest:
                if item.tag!=OPF+"item" or not item.get("id") or item.get("id") in byid:
                    raise ValueError("ambiguous manifest")
                byid[item.get("id")]=item
            rows=[]
            for ref in spine:
                if ref.tag!=OPF+"itemref":
                    raise ValueError("unsupported spine child")
                item=byid.get(ref.get("idref"))
                if item is None or item.get("media-type")!="application/xhtml+xml" or item.get("fallback") is not None:
                    raise ValueError("unresolved or unsupported spine reference")
                res=str(PurePosixPath(opf).parent / relative(item.get("href")))
                if res not in names or archive.getinfo(res).is_dir():
                    raise ValueError("missing spine resource")
                linear=ref.get("linear","yes")
                if linear not in ("yes","no"):
                    raise ValueError("unknown linear declaration")
                rows.append({"resource":res,"linear":linear})
            if not rows:
                raise ValueError("empty spine")
            return rows

def compare(approved,candidate):
    expected=review(approved)
    actual=review(candidate)
    return {"matched":expected==actual,"approved":expected,"candidate":actual}

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("approved",type=Path)
    p.add_argument("candidate",type=Path)
    a=p.parse_args(argv)
    try: result=compare(a.approved,a.candidate)
    except (OSError, ValueError, KeyError, RuntimeError, ET.ParseError, zipfile.BadZipFile, NotImplementedError, EOFError, zlib.error) as exc:
        print(json.dumps({"matched":None,"status":"review_unavailable","reason":str(exc)}))
        return 2
    print(json.dumps(result,ensure_ascii=False,sort_keys=True))
    return int(not result["matched"])

if __name__=="__main__": raise SystemExit(main())
