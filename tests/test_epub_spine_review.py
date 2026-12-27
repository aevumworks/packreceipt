import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import warnings
import zipfile
from xml.etree.ElementTree import ParseError

from examples.epub_spine_review import compare, review, MAX_XML

CONTAINER = b'<container xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles><rootfile full-path="book/content.opf" media-type="application/oebps-package+xml"/></rootfiles></container>'
OPF = b'<package xmlns="http://www.idpf.org/2007/opf" version="3.0"><manifest><item id="a" href="a.xhtml" media-type="application/xhtml+xml"/><item id="b" href="b.xhtml" media-type="application/xhtml+xml"/></manifest><spine><itemref idref="a"/><itemref idref="b" linear="no"/></spine></package>'

class SpineReviewTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.approved=self.archive("approved",OPF)

    def archive(self, name, opf, container=CONTAINER, *, omit=None, extra=None, b=b"second"):
        path=self.root/(name+".epub")
        with zipfile.ZipFile(path,"w",compression=zipfile.ZIP_DEFLATED) as z:
            for member,data in (("META-INF/container.xml",container),("book/content.opf",opf),("book/a.xhtml",b"first"),("book/b.xhtml",b)):
                if member != omit:
                    z.writestr(member,data)
            if extra:
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore",UserWarning)
                    z.writestr(*extra)
        return path

    def test_order_linear_and_id_controls(self):
        baseline=review(self.approved)
        self.assertEqual(baseline,[{"resource":"book/a.xhtml","linear":"yes"},{"resource":"book/b.xhtml","linear":"no"}])
        for name,doc,want in (
            ("same",OPF,True),
            ("rename",OPF.replace(b'id="a"',b'id="x"').replace(b'idref="a"',b'idref="x"'),True),
            ("explicit",OPF.replace(b'<itemref idref="a"/>',b'<itemref idref="a" linear="yes"/>'),True),
            ("swap",OPF.replace(b'<itemref idref="a"/><itemref idref="b" linear="no"/>',b'<itemref idref="b" linear="no"/><itemref idref="a"/>'),False),
            ("duplicate",OPF.replace(b'idref="b"',b'idref="a"'),False),
            ("omission",OPF.replace(b'<itemref idref="b" linear="no"/>',b''),False),
            ("linear",OPF.replace(b'linear="no"',b'linear="yes"'),False),
        ):
            with self.subTest(name=name):
                self.assertEqual(compare(self.approved,self.archive(name,doc))["matched"],want)
        # Declaration equality is deliberately not a content-byte acceptance.
        self.assertTrue(compare(self.approved,self.archive("new_bytes",OPF,b=b"changed"))["matched"])

    def test_unsupported_is_not_a_match(self):
        controls = {
            "malformed":OPF[:-7],
            "version":OPF.replace(b'version="3.0"',b'version="2.0"'),
            "unknown_id":OPF.replace(b'idref="a"',b'idref="missing"'),
            "duplicate_id":OPF.replace(b'id="b"',b'id="a"'),
            "empty_spine":OPF.replace(b'<itemref idref="a"/><itemref idref="b" linear="no"/>',b''),
            "uri":OPF.replace(b'href="a.xhtml"',b'href="https://example.invalid/a.xhtml"'),
            "escaped":OPF.replace(b'href="a.xhtml"',b'href="%61.xhtml"'),
            "traversal":OPF.replace(b'href="a.xhtml"',b'href="../a.xhtml"'),
            "absolute":OPF.replace(b'href="a.xhtml"',b'href="/a.xhtml"'),
            "missing":OPF.replace(b'href="a.xhtml"',b'href="missing.xhtml"'),
            "fallback":OPF.replace(b'id="a"',b'id="a" fallback="b"'),
            "media":OPF.replace(b'application/xhtml+xml',b'image/png'),
            "linear":OPF.replace(b'linear="no"',b'linear="maybe"'),
            "xmlbase":OPF.replace(b'version="3.0"',b'version="3.0" xml:base="elsewhere/"'),
            "dtd":b'<!DOCTYPE package [<!ENTITY x "a">]>'+OPF,
            "encoding":b'<?xml version="1.0" encoding="ISO-8859-1"?>'+OPF,
            "oversize": OPF+b" "*(MAX_XML+1),
        }
        for name,doc in controls.items():
            with self.subTest(name=name), self.assertRaises((ValueError,KeyError,zipfile.BadZipFile,ParseError)):
                review(self.archive(name,doc))
        with self.assertRaises(ValueError):
            review(self.archive("two_rootfiles",OPF,CONTAINER.replace(b'</rootfiles>',b'<rootfile full-path="other.opf"/></rootfiles>')))
        with self.assertRaises(ValueError):
            review(self.archive("ambiguous_zip",OPF,extra=("book/content.opf",OPF)))
        with self.assertRaises(ValueError):
            review(self.archive("absent_resource",OPF,omit="book/b.xhtml"))

    def test_cli_readonly_and_tristate(self):
        cases=[(self.approved,0,True),(self.archive("swapped",OPF.replace(b'idref="a"',b'idref="b"')),1,False),(self.archive("absent",OPF,omit="book/b.xhtml"),2,None)]
        for path,code,match in cases:
            with self.subTest(path=path.name):
                before=(self.approved.read_bytes(),path.read_bytes())
                p=subprocess.run([sys.executable,"-B","-m","examples.epub_spine_review",str(self.approved),str(path)],capture_output=True,text=True)
                self.assertEqual(p.returncode,code,p.stderr)
                self.assertIs(json.loads(p.stdout)["matched"],match)
                self.assertEqual(before,(self.approved.read_bytes(),path.read_bytes()))

if __name__=="__main__":
    unittest.main()
