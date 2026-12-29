import gzip
import hashlib
import io
from pathlib import Path
import subprocess
import sys
import tarfile
import unittest

from packreceipt.oci_path_projection import project, review
import test_oci_layer_review as fixture
from test_oci_layer_review import GZIP, digest

TARGET = "etc/fixture"
ROOT = Path(__file__).resolve().parents[1]


def layer(items):
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode="w") as archive:
        for path, content in items:
            member = tarfile.TarInfo(path)
            if content is None:
                member.type = tarfile.SYMTYPE
                member.linkname = "other"
                archive.addfile(member)
            else:
                member.size = len(content)
                archive.addfile(member, io.BytesIO(content))
    return out.getvalue()


class PathProjectionTests(unittest.TestCase):
    def test_whiteouts_apply_only_to_lower_layers(self):
        a = layer([(TARGET,b"old")])
        for whiteout in ("etc/.wh.fixture","etc/.wh..wh..opq",".wh.etc"):
            self.assertFalse(project([a,layer([(whiteout,b"")])], TARGET)["present"])
            for entries in ([(whiteout,b""),(TARGET,b"new")],[(TARGET,b"new"),(whiteout,b"")]):
                self.assertEqual(project([a,layer(entries)],TARGET)["file"]["sha256"],hashlib.sha256(b"new").hexdigest())
        self.assertEqual(project([a,layer([("etc/.wh.unrelated",b"")])],TARGET)["file"]["layer"],0)

    def test_ambiguous_selected_paths_refused(self):
        for entries in ([(TARGET,None)], [("etc",None)], [(TARGET,b"a"),(TARGET,b"b")], [(TARGET+"/child", b"a")], [("etc/.wh.fixture",b"not empty")], [("../etc/fixture",b"a")]):
            with self.assertRaises(ValueError):
                project([layer(entries)], TARGET)

    def test_real_tar_projection_through_digest_chain(self):
        # Existing fixture builder uses independent descriptor hashes.
        stage=fixture.OciLayerTests();stage.setUp()
        self.addCleanup(stage.doCleanups)
        a,b=layer([(TARGET,b"old")]),layer([("etc/.wh.fixture",b"")])
        layers=[stage.blob(gzip.compress(x),GZIP,".blob") for x in (a,b)]
        pin=stage.stage(layers,[digest(a),digest(b)])
        self.assertFalse(review(stage.manifest,stage.root,stage.root,pin,TARGET)["present"])
        def cli(expect):
            return subprocess.run([sys.executable,"-S","-B","-m","packreceipt","oci-path-review",str(stage.manifest),str(stage.root),str(stage.root),"--require-manifest-digest",pin,"--path",TARGET,*expect],cwd=ROOT,capture_output=True).returncode
        self.assertEqual(cli(["--expect-absent"]),0)
        self.assertEqual(cli(["--expect-sha256",hashlib.sha256(b"old").hexdigest()]),1)
        pin=stage.stage(layers,[digest(b),digest(a)])
        self.assertEqual(cli(["--expect-absent"]),2)
