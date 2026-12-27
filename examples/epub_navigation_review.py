"""Compare EPUB3 TOC and optional referenced NCX local link declarations."""
import argparse
import json
from pathlib import Path, PurePosixPath
import zipfile
import zlib
from xml.etree import ElementTree as ET

from examples.epub_spine_review import OPF, CONTAINER, MAX_ZIP, relative, parse_xml, one

HTML = "{http://www.w3.org/1999/xhtml}"
EPUB = "{http://www.idpf.org/2007/ops}"
NCX = "{http://www.daisy.org/z3986/2005/ncx/}"


def local_target(archive, source, href, spine_paths, documents):
    if not href:
        raise ValueError("missing target")
    parts = href.split("#")
    if len(parts) > 2:
        raise ValueError("ambiguous fragment")
    name = str(PurePosixPath(source).parent / relative(parts[0])) if parts[0] else source
    if name not in spine_paths:
        raise ValueError("target outside reviewed XHTML spine")
    fragment = parts[1] if len(parts) == 2 else None
    if fragment is not None:
        relative(fragment)
        if "/" in fragment:
            raise ValueError("unsupported fragment")
        if name not in documents:
            if len(documents) >= 64:
                raise ValueError("fragment document budget exceeded")
            doc = parse_xml(archive, name, allow_html_doctype=True)
            if doc.tag != HTML + "html":
                raise ValueError("target not XHTML")
            documents[name] = [node.get("id") for node in doc.iter() if node.get("id") is not None]
        if documents[name].count(fragment) != 1:
            raise ValueError("missing or ambiguous target fragment")
    return {"resource": name, "fragment": fragment}


def label(node):
    # Literal simple text labels only. Images, scripts and generated labels
    # would need independent rendering evidence, not textContent guessing.
    if list(node) or node.text is None or not node.text.strip():
        raise ValueError("unsupported navigation label")
    return node.text


def review(path):
    with Path(path).open("rb") as stream:
        if stream.seek(0, 2) > MAX_ZIP:
            raise ValueError("archive exceeds review budget")
        stream.seek(0)
        with zipfile.ZipFile(stream) as z:
            members = z.infolist()
            names = {i.filename for i in members}
            if len(members)>100_000 or len(names)!=len(members) or any(i.orig_filename!=i.filename for i in members):
                raise ValueError("ambiguous archive inventory")
            container = parse_xml(z, "META-INF/container.xml")
            if container.tag != CONTAINER+"container":
                raise ValueError("unsupported container")
            root = one(one(container, CONTAINER+"rootfiles"), CONTAINER+"rootfile")
            if root.get("media-type") != "application/oebps-package+xml":
                raise ValueError("unsupported package media type")
            opf = relative(root.get("full-path"))
            doc = parse_xml(z, opf)
            if doc.tag != OPF+"package" or doc.get("version") != "3.0":
                raise ValueError("unsupported package")
            manifest = one(doc, OPF+"manifest")
            spine = one(doc, OPF+"spine")
            byid = {}
            for item in manifest:
                id_ = item.get("id")
                if item.tag != OPF+"item" or not id_ or id_ in byid:
                    raise ValueError("ambiguous manifest")
                byid[id_] = item
            def member(item, media):
                if item is None or item.get("media-type") != media or item.get("fallback") is not None:
                    raise ValueError("unsupported manifest item")
                name = str(PurePosixPath(opf).parent / relative(item.get("href")))
                if name not in names or z.getinfo(name).is_dir():
                    raise ValueError("missing local member")
                return name
            spine_paths = set()
            for ref in spine:
                if ref.tag != OPF+"itemref":
                    raise ValueError("unsupported spine")
                spine_paths.add(member(byid.get(ref.get("idref")), "application/xhtml+xml"))
            nav = [i for i in manifest if "nav" in i.get("properties", "").split()]
            if len(nav) != 1:
                raise ValueError("missing or ambiguous navigation manifest")
            nav_path = member(nav[0], "application/xhtml+xml")
            nav_doc = parse_xml(z, nav_path, allow_html_doctype=True)
            if nav_doc.tag != HTML+"html":
                raise ValueError("unsupported navigation document")
            toc = [node for node in nav_doc.iter(HTML+"nav") if "toc" in node.get(EPUB+"type", "").split()]
            if len(toc) != 1:
                raise ValueError("missing or ambiguous TOC")
            docs = {}
            def walk_list(ol, depth=0):
                if depth >= 32 or not len(ol):
                    raise ValueError("unsupported navigation hierarchy")
                rows = []
                for li in ol:
                    if li.tag != HTML+"li" or len(li) not in (1,2):
                        raise ValueError("unsupported list item")
                    a = li[0]
                    if a.tag != HTML+"a":
                        raise ValueError("unsupported non-link label")
                    row = {"label":label(a),"target":local_target(z,nav_path,a.get("href"),spine_paths,docs),"children":[]}
                    if len(li)==2:
                        if li[1].tag != HTML+"ol":
                            raise ValueError("unsupported nested list")
                        row["children"] = walk_list(li[1],depth+1)
                    rows.append(row)
                return rows
            modern = walk_list(one(toc[0],HTML+"ol"))
            legacy = None
            if spine.get("toc") is not None:
                ncx_path = member(byid.get(spine.get("toc")), "application/x-dtbncx+xml")
                ncx_doc = parse_xml(z,ncx_path)
                if ncx_doc.tag != NCX+"ncx":
                    raise ValueError("unsupported NCX")
                def walk_points(parent, depth=0):
                    if depth>=32:
                        raise ValueError("unsupported NCX hierarchy")
                    rows=[]
                    for point in parent.findall(NCX+"navPoint"):
                        text=one(one(point,NCX+"navLabel"),NCX+"text")
                        content=one(point,NCX+"content")
                        rows.append({"label":label(text),"target":local_target(z,ncx_path,content.get("src"),spine_paths,docs),"children":walk_points(point,depth+1)})
                    return rows
                legacy=walk_points(one(ncx_doc,NCX+"navMap"))
                if not legacy:
                    raise ValueError("empty NCX")
            return {"toc":modern,"ncx":legacy}


def compare(approved, candidate):
    expected=review(approved)
    actual=review(candidate)
    return {"matched":expected==actual,"same_toc":expected["toc"]==actual["toc"],
            "same_ncx":expected["ncx"]==actual["ncx"],"approved":expected,"candidate":actual}


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("approved",type=Path)
    parser.add_argument("candidate",type=Path)
    args=parser.parse_args(argv)
    try:
        result=compare(args.approved,args.candidate)
    except (OSError,ValueError,KeyError,RuntimeError,ET.ParseError,zipfile.BadZipFile,EOFError,zlib.error,NotImplementedError) as exc:
        print(json.dumps({"matched":None,"status":"review_unavailable","reason":str(exc)}))
        return 2
    print(json.dumps(result,ensure_ascii=False,sort_keys=True))
    return int(not result["matched"])


if __name__=="__main__":
    raise SystemExit(main())
