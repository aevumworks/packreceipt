"""Show why the payload manifest alone cannot establish EPUB media identification."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import zipfile

MIME = b"application/epub+zip"
MEMBERS = {
    "mimetype": MIME,
    "META-INF/container.xml": b'<container xmlns="urn:oasis:names:tc:opendocument:xmlns:container" version="1.0"><rootfiles><rootfile full-path="book.opf" media-type="application/oebps-package+xml"/></rootfiles></container>',
    "book.opf": b'<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="id"><metadata xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:identifier id="id">urn:example:receipt</dc:identifier><dc:title>Receipt fixture</dc:title><dc:language>en</dc:language><meta property="dcterms:modified">2026-01-01T00:00:00Z</meta></metadata><manifest><item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/></manifest><spine><itemref idref="nav"/></spine></package>',
    "nav.xhtml": b'<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops"><head><title>Receipt fixture</title></head><body><nav epub:type="toc"><ol><li><a href="nav.xhtml">Contents</a></li></ol></nav></body></html>',
}
CASES = ("baseline", "reordered", "deflated_mimetype", "mimetype_extra")


def generate(path, case):
    names = list(MEMBERS)
    if case == "reordered":
        names[0], names[1] = names[1], names[0]
    with zipfile.ZipFile(path, "w") as archive:
        for name in names:
            info = zipfile.ZipInfo(name)
            info.compress_type = zipfile.ZIP_DEFLATED
            if name == "mimetype":
                if case != "deflated_mimetype":
                    info.compress_type = zipfile.ZIP_STORED
                if case == "mimetype_extra":
                    info.extra = b"\x0d\xf0\x04\x00test"
            archive.writestr(info, MEMBERS[name])


def replay():
    if not shutil.which("file") or not shutil.which("unzip"):
        raise RuntimeError("install file and unzip for this optional replay")
    expected = {name: hashlib.sha256(data).hexdigest() for name, data in MEMBERS.items()}
    rows = {}
    with tempfile.TemporaryDirectory() as root:
        for case in CASES:
            path = Path(root) / (case + ".epub")
            generate(path, case)
            with zipfile.ZipFile(path) as archive:
                actual = {i.filename: hashlib.sha256(archive.read(i)).hexdigest()
                          for i in archive.infolist()}
                info = archive.getinfo("mimetype")
                rows[case] = {
                    "payload_manifest_equal": actual == expected,
                    "zip_crc_ok": archive.testzip() is None,
                    "unzip_test_exit": subprocess.run(["unzip", "-tqq", str(path)], capture_output=True, check=False).returncode,
                    "file_mime": subprocess.check_output(["file", "-b", "--mime-type", str(path)], text=True).strip(),
                    "mimetype_first": info.header_offset == 0,
                    "mimetype_stored": info.compress_type == zipfile.ZIP_STORED,
                    "mimetype_no_extra": not info.extra,
                }
    return rows


if __name__ == "__main__":
    print(json.dumps(replay(), indent=2, sort_keys=True))
