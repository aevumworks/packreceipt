import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from examples.svg_image_manifest_review import direct_images, review
from packreceipt.core import scan

SVG = ('<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink">'
       '<image xlink:href="assets/tile%20one.png"/></svg>').encode()


class SVGImageReceiptTests(unittest.TestCase):
    def test_real_folder_receipts_and_same_length_substitution(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            a, b = root / "approved", root / "received"
            for p in (a, b):
                (p / "slides/assets").mkdir(parents=True)
                (p / "slides/frame.svg").write_bytes(SVG)
                (p / "slides/assets/tile one.png").write_bytes(b"RGB1")
            before = scan(a)
            ref = a / "slides/frame.svg"
            received = b / "slides/assets/tile one.png"
            path = "slides/frame.svg"
            image = "slides/assets/tile one.png"
            self.assertTrue(review(SVG,path,before,scan(b))["matches"])
            received.write_bytes(b"RGB2")
            self.assertEqual(review(SVG,path,before,scan(b))["files"][image],"changed")
            (b / "slides/frame.svg").write_bytes(SVG + b" ")
            self.assertEqual(review(SVG,path,before,scan(b))["files"][path],"changed")
            received.unlink()
            after = scan(b)
            self.assertEqual(review(SVG,path,before,after)["files"][image],"missing")
            m1, m2 = root / "before.json", root / "after.json"
            m1.write_text(json.dumps(before),encoding="utf-8")
            m2.write_text(json.dumps(after),encoding="utf-8")
            pin = hashlib.sha256(m1.read_bytes()).hexdigest()
            args = [sys.executable,"-m","examples.svg_image_manifest_review",str(ref),path,
                    str(m1),str(m2),"--approved-manifest-sha256"]
            proc = subprocess.run(args + [pin],capture_output=True)
            self.assertEqual(proc.returncode,1,proc.stderr)
            self.assertEqual(json.loads(proc.stdout),review(SVG,path,before,after))
            self.assertEqual(subprocess.run(args+["0"*64],capture_output=True).returncode,2)
            with self.assertRaises(ValueError): review(SVG+b" ",path,before,after)
            incomplete = dict(before,files=[f for f in before["files"] if f["path"]!=image])
            with self.assertRaises(ValueError): review(SVG,path,incomplete,after)

    def test_uri_and_xml_ambiguities_refused(self):
        for value in ("../tile.png","%2e%2e/tile.png","/tmp/tile.png","https://example.com/a",
                      "file:///tmp/a","a%2Fb.png","a%5cb.png","a%2520b.png","a%ZZ.png","a%FF.png",
                      "a.png?query","a.png#frag","a:b.png","a%00b.png","a b.png","a%3Fb.png"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    direct_images(SVG.replace(b"assets/tile%20one.png",value.encode()),"frame.svg")
        for data in (b'<!DOCTYPE svg [<!ENTITY x "a">]>'+SVG,
                     SVG.replace(b"<image ",b'<image xml:base="assets/" '),
                     SVG.replace(b"<image ",b'<image href="x.png" '),
                     SVG.replace(b"xlink:href=",b"other="),
                     SVG.replace(b"assets/tile%20one.png",b"data:image/svg+xml;base64,AAAA")):
            with self.assertRaises(ValueError): direct_images(data,"frame.svg")

    def test_multiple_images_and_embedded_raster_declaration(self):
        data=SVG.replace(b"</svg>",b'<image href="assets/tile%20one.png"/>'
                                    b'<image href="data:image/png;base64,AA=="/></svg>')
        self.assertEqual(direct_images(data,"nested/frame.svg"),(["nested/assets/tile one.png"],1))


if __name__ == "__main__":
    unittest.main()
