import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile

from examples.epub_navigation_review import compare, review
from examples.epub_navigation_replay import swap, add_fragment

CONTAINER=b'<container xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles><rootfile full-path="book/content.opf" media-type="application/oebps-package+xml"/></rootfiles></container>'
OPF=b'<package xmlns="http://www.idpf.org/2007/opf" version="3.0"><manifest><item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/><item id="a" href="a.xhtml" media-type="application/xhtml+xml"/><item id="b" href="b.xhtml" media-type="application/xhtml+xml"/><item id="ncx" href="toc.ncx" media-type="application/x-dtbncx+xml"/></manifest><spine toc="ncx"><itemref idref="a"/><itemref idref="b"/></spine></package>'
NAV=b'<?xml version="1.0" encoding="UTF-8"?><!DOCTYPE html><html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops"><body><nav epub:type="toc"><ol><li><a href="a.xhtml#one">A</a><ol><li><a href="b.xhtml#two">B</a></li></ol></li></ol></nav></body></html>'
NCX=b'<ncx xmlns="http://www.daisy.org/z3986/2005/ncx/"><navMap><navPoint><navLabel><text>A</text></navLabel><content src="a.xhtml#one"/><navPoint><navLabel><text>B</text></navLabel><content src="b.xhtml#two"/></navPoint></navPoint></navMap></ncx>'
A=b'<html xmlns="http://www.w3.org/1999/xhtml"><body><p id="one">A</p></body></html>'
B=b'<html xmlns="http://www.w3.org/1999/xhtml"><body><p id="two">B</p></body></html>'


class NavigationReviewTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.baseline=self.archive("baseline")

    def archive(self,name,nav=NAV,ncx=NCX,opf=OPF,a=A):
        path=self.root/(name+".epub")
        with zipfile.ZipFile(path,"w") as z:
            for n,data in (("META-INF/container.xml",CONTAINER),("book/content.opf",opf),
                           ("book/nav.xhtml",nav),("book/toc.ncx",ncx),("book/a.xhtml",a),("book/b.xhtml",B)):
                z.writestr(n,data)
        return path

    def test_independent_nested_toc_and_legacy(self):
        r=review(self.baseline)
        self.assertEqual(r["toc"],r["ncx"])
        self.assertEqual(r["toc"][0]["children"][0]["target"],{"resource":"book/b.xhtml","fragment":"two"})
        modern=self.archive("modern",nav=NAV.replace(b'a.xhtml#one',b'b.xhtml#two'))
        old=self.archive("legacy",ncx=NCX.replace(b'a.xhtml#one',b'b.xhtml#two'))
        no_legacy=self.archive("no_legacy",opf=OPF.replace(b' toc="ncx"',b''))
        for path,expected in ((self.baseline,(True,True)),(modern,(False,True)),(old,(True,False)),(no_legacy,(True,False))):
            x=compare(self.baseline,path)
            self.assertEqual((x["same_toc"],x["same_ncx"]),expected)
            self.assertEqual(x["matched"],all(expected))

    def test_unsupported_navigation_does_not_pass(self):
        variants={
            "stale":NAV.replace(b'#one',b'#missing'),
            "external":NAV.replace(b'a.xhtml#one',b'https://example.invalid/a.xhtml'),
            "traversal":NAV.replace(b'a.xhtml#one',b'../a.xhtml'),
            "escaped":NAV.replace(b'#one',b'#%6fne'),
            "query":NAV.replace(b'a.xhtml#one',b'a.xhtml?x'),
            "dtd":NAV.replace(b'<!DOCTYPE html>',b'<!DOCTYPE html SYSTEM "https://example.invalid/x">'),
            "xmlbase":NAV.replace(b'<body>',b'<body xml:base="elsewhere/">'),
            "complexlabel":NAV.replace(b'>A</a>',b'><em>A</em></a>'),
            "no_toc":NAV.replace(b'epub:type="toc"',b'epub:type="landmarks"'),
        }
        for name,nav in variants.items():
            with self.subTest(name=name), self.assertRaises(ValueError):
                review(self.archive(name,nav=nav))
        with self.assertRaises(ValueError):
            review(self.archive("duplicate_anchor",a=A.replace(b'</body>',b'<p id="one">dup</p></body>')))

    def test_cli_tristate_and_readonly(self):
        changed=self.archive("changed",nav=NAV.replace(b'>A</a>',b'>Other</a>'))
        missing=self.archive("missing",nav=NAV.replace(b'#one',b'#missing'))
        for path,code,match in ((self.baseline,0,True),(changed,1,False),(missing,2,None)):
            before=(self.baseline.read_bytes(),path.read_bytes())
            p=subprocess.run([sys.executable,"-B","-m","examples.epub_navigation_review",str(self.baseline),str(path)],capture_output=True,text=True)
            self.assertEqual(p.returncode,code,p.stderr)
            self.assertIs(json.loads(p.stdout)["matched"],match)
            self.assertEqual(before,(self.baseline.read_bytes(),path.read_bytes()))


class NativeReplayTargetMutationTest(unittest.TestCase):
    def test_mutates_complete_targets_with_or_without_heading_fragments(self):
        for attribute in (b"href",b"src"):
            for quote in (b'"',b"'"):
                for a_frag,b_frag in ((b"",b""),(b"#north",b"#south")):
                    a=b"text/ch001.xhtml"+a_frag
                    b=b"text/ch002.xhtml"+b_frag
                    def element(value):
                        return attribute+b"="+quote+value+quote
                    data=element(a)+b" "+element(b)
                    self.assertEqual(swap(data),element(b)+b" "+element(a))
                    self.assertEqual(add_fragment(data,b"north-alt"),
                                     element(b"text/ch001.xhtml#north-alt")+b" "+element(b))
