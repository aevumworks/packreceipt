import json
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile
import unittest

from packreceipt.oci_layout_delivery import review

ROOT=Path(__file__).resolve().parents[1]
fixture=runpy.run_path(str(ROOT/"examples"/"oci-platform"/"oci_layout_copy_replay.py"))


class LayoutDeliveryTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.p=Path(temp.name)
        self.src=self.p/"source"
        self.idx,self.rows=fixture["build"](self.src)
        self.single=self.p/"single"
        self.full=self.p/"all"
        shutil.copytree(self.src,self.single)
        shutil.copytree(self.src,self.full)
        # Physical extra blobs can remain but are not reachable by the
        # selected reference; this is intentionally not a native Skopeo copy.
        selected=dict(self.rows[0],annotations={"org.opencontainers.image.ref.name":"fixture"})
        (self.single/"index.json").write_bytes(fixture["encode"]({"schemaVersion":2,"manifests":[selected]}))

    def receipt(self,dst,only=None):
        return review(self.src,dst,"fixture",self.idx["digest"],only)

    def test_scope_is_not_inferred_from_success(self):
        a=self.receipt(self.single)
        self.assertFalse(a["matched"])
        self.assertEqual(a["missing_manifest_digests"],[self.rows[1]["digest"]])
        self.assertTrue(self.receipt(self.full)["matched"])
        self.assertTrue(self.receipt(self.single,self.rows[0]["digest"])["matched"])
        self.assertFalse(self.receipt(self.full,self.rows[0]["digest"])["matched"])

    def test_corrupt_reachable_layer_and_wrong_pin_refused(self):
        m=json.loads((self.full/"blobs"/"sha256"/self.rows[0]["digest"][7:]).read_bytes())
        layer=self.full/"blobs"/"sha256"/m["layers"][0]["digest"][7:]
        raw=layer.read_bytes()
        layer.write_bytes(b"x"+raw[1:])
        with self.assertRaises(ValueError):
            self.receipt(self.full)
        with self.assertRaises(ValueError):
            review(self.src,self.single,"fixture","sha256:"+"0"*64)
        with self.assertRaises(ValueError):
            self.receipt(self.single,"sha256:"+"f"*64)

    def test_cli_scope_and_missing_reference(self):
        def run(dst,flags):
            return subprocess.run([sys.executable,"-S","-B","-m","packreceipt","oci-layout-delivery-review",str(self.src),str(dst),"--ref","fixture","--require-source-digest",self.idx["digest"],*flags],cwd=ROOT,capture_output=True).returncode
        self.assertEqual(run(self.single,["--all"]),1)
        self.assertEqual(run(self.full,["--all"]),0)
        self.assertEqual(run(self.single,["--only-manifest",self.rows[0]["digest"]]),0)
        self.assertEqual(run(self.full,[]),2)

    def test_exact_copy_can_preserve_wrong_diffid(self):
        src=self.p/"wrong-source"
        dst=self.p/"wrong-all"
        idx,rows=fixture["build"](src,wrong_diffid=True)
        shutil.copytree(src,dst)
        self.assertTrue(review(src,dst,"fixture",idx["digest"])["matched"])
        strict=review(src,dst,"fixture",idx["digest"],verify_diffids=True)
        self.assertTrue(strict["diffids_checked"])
        self.assertFalse(strict["matched"])
        self.assertFalse(strict["diffids_verified"])
        self.assertEqual([r["diffids"][0]["matched"] for r in strict["delivered"]],[True,False])
        self.assertTrue(review(self.src,self.full,"fixture",self.idx["digest"],verify_diffids=True)["matched"])
        # Explicit single-manifest contract does not claim the other child.
        self.assertTrue(review(src,self.single,"fixture",idx["digest"],rows[0]["digest"],verify_diffids=True)["matched"])
