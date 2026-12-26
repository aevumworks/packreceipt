"""Compare a pinned SVG's direct local image dependencies against two receipts.

No href is opened, rendered, or downloaded. This is not an SVG resolver.
"""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import sys
from urllib.parse import unquote_to_bytes, urlsplit
from xml.etree import ElementTree as ET

from packreceipt.core import load_manifest, validate_manifest, validate_path

SVG = "{http://www.w3.org/2000/svg}"
XLINK = "{http://www.w3.org/1999/xlink}href"
XML_BASE = "{http://www.w3.org/XML/1998/namespace}base"
MAX_SVG = 1024 * 1024


def local_path(href):
    if (not href or any(c.isspace() or ord(c) < 32 for c in href)
            or re.search(r"%(?![0-9a-fA-F]{2})|%2[fF]|%5[cC]", href)
            or any(c in href for c in "\\?#")):
        raise ValueError("unsupported or ambiguous image URI")
    uri = urlsplit(href)
    if uri.scheme or uri.netloc or uri.query or uri.fragment:
        raise ValueError("only direct relative paths supported")
    decoded = unquote_to_bytes(uri.path).decode("utf-8", errors="strict")
    if any(c in decoded for c in "%:#?\\") or any(ord(c) < 32 for c in decoded):
        raise ValueError("unsupported decoded path")
    return validate_path(decoded)


def direct_images(raw, svg_path):
    if len(raw) > MAX_SVG:
        raise ValueError("SVG byte budget exceeded")
    text = raw.decode("utf-8-sig")
    if "\x00" in text or re.search(r"<!\s*(?:DOCTYPE|ENTITY)", text, re.I):
        raise ValueError("XML declarations or NUL unsupported")
    root = ET.fromstring(text)
    if root.tag != SVG + "svg":
        raise ValueError("not an SVG root")
    parent = PurePosixPath(validate_path(svg_path)).parent
    names = set()
    embedded = 0
    for node in root.iter():
        if XML_BASE in node.attrib:
            raise ValueError("xml:base unsupported")
        if node.tag != SVG + "image":
            continue
        refs = [node.attrib[k] for k in ("href", XLINK) if k in node.attrib]
        if len(refs) != 1:
            raise ValueError("image requires one explicit href")
        href = refs[0]
        if href.startswith(("data:image/png;base64,", "data:image/jpeg;base64,",
                            "data:image/webp;base64,", "data:image/gif;base64,")):
            embedded += 1
            continue
        names.add(validate_path((parent / local_path(href)).as_posix()))
    if not names:
        raise ValueError("no direct linked image dependencies")
    return sorted(names), embedded


def review(raw, svg_path, approved, received):
    expected = {f["path"]: f for f in validate_manifest(approved)["files"]}
    actual = {f["path"]: f for f in validate_manifest(received)["files"]}
    svg_path = validate_path(svg_path)
    source = expected.get(svg_path)
    if not source or source["sha256"] != hashlib.sha256(raw).hexdigest() or source["size"] != len(raw):
        raise ValueError("provided SVG is not the independently approved document")
    names, embedded = direct_images(raw, svg_path)
    # Inspect manifest metadata only. No URI or resource file is opened here.
    needed = sorted({svg_path, *names})
    if any(name not in expected for name in needed):
        raise ValueError("approved receipt does not contain all direct image dependencies")
    results = {}
    for name in needed:
        old = expected[name]
        new = actual.get(name)
        if new is None:
            results[name] = "missing"
        elif (old["size"], old["sha256"]) != (new["size"], new["sha256"]):
            results[name] = "changed"
        else:
            results[name] = "matched"
    return {"matches": all(v == "matched" for v in results.values()),
            "svg": svg_path, "direct_linked_images": names,
            "embedded_raster_declarations": embedded, "files": results}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("approved_svg", type=Path, help="explicit trusted reference file")
    parser.add_argument("svg_path", help="reference SVG's relative path within both receipts")
    parser.add_argument("approved_manifest", type=Path)
    parser.add_argument("received_manifest", type=Path)
    parser.add_argument("--approved-manifest-sha256", required=True)
    args = parser.parse_args(argv)
    try:
        with args.approved_svg.open("rb") as stream:
            raw = stream.read(MAX_SVG + 1)
        result = review(raw, args.svg_path,
                        load_manifest(args.approved_manifest, expected_sha256=args.approved_manifest_sha256),
                        load_manifest(args.received_manifest))
    except (OSError, UnicodeError, ValueError, ET.ParseError) as exc:
        print(f"review unavailable: {type(exc).__name__}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0 if result["matches"] else 1


if __name__ == "__main__":
    sys.exit(main())
