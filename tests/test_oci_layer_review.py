import gzip
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import unittest

from packreceipt.oci_layer_review import diffid, review

ROOT=Path(__file__).resolve().parents[1]
MAN="application/vnd.oci.image.manifest.v1+json"
CFG="application/vnd.oci.image.config.v1+json"
GZIP="application/vnd.oci.image.layer.v1.tar+gzip"
TAR="application/vnd.oci.image.layer.v1.tar"


def digest(data):return "sha256:"+hashlib.sha256(data).hexdigest()
def encode(obj):return json.dumps(obj,sort_keys=True,separators=(",",":")).encode()
def archive(value):
    stream=io.BytesIO()
    with tarfile.open(fileobj=stream,mode="w") as tar:
        h=tarfile.TarInfo("fixture.txt");h.size=len(value);tar.addfile(h,io.BytesIO(value))
    return stream.getvalue()


class OciLayerTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup);self.root=Path(temp.name)
        self.manifest=self.root/"manifest.json"
    def blob(self,data,media,suffix):
        d=digest(data);(self.root/(d[7:]+suffix)).write_bytes(data)
        return {"mediaType":media,"digest":d,"size":len(data)}
    def stage(self,layers,diffids):
        c=self.blob(encode({"rootfs":{"type":"layers","diff_ids":diffids}}),CFG,".json")
        raw=encode({"schemaVersion":2,"mediaType":MAN,"config":c,"layers":layers});self.manifest.write_bytes(raw);return digest(raw)
    def inspect(self,pin):return review(self.manifest,self.root,self.root,pin)

    def test_same_uncompressed_content_different_transport_hashes(self):
        a=archive(b"fixture payload\n");g1=gzip.compress(a,mtime=0);g2=gzip.compress(a,mtime=1)
        self.assertNotEqual(digest(g1),digest(g2));ls=[self.blob(g1,GZIP,".blob"),self.blob(g2,GZIP,".blob"),self.blob(a,TAR,".blob")]
        r=self.inspect(self.stage(ls,[digest(a)]*3))
        self.assertTrue(r["matched"]);self.assertEqual([x["uncompressed_bytes"] for x in r["layers"]],[len(a)]*3)
        self.assertFalse(r["tar_extracted"])

    def test_valid_transport_digests_and_config_hash_but_wrong_diffids(self):
        a,b=archive(b"old"),archive(b"new");ls=[self.blob(gzip.compress(a),GZIP,".blob"),self.blob(gzip.compress(b),GZIP,".blob")]
        r=self.inspect(self.stage(ls,[digest(b),digest(a)]));self.assertFalse(r["matched"])
        self.assertEqual([x["matched"] for x in r["layers"]],[False,False])
        self.assertTrue(self.inspect(self.stage(ls,[digest(a),digest(b)]))["matched"])

    def test_layer_tamper_truncation_invalid_gzip_and_budget(self):
        a=archive(b"fixture");g=gzip.compress(a);d=self.blob(g,GZIP,".blob");pin=self.stage([d],[digest(a)])
        p=self.root/(d["digest"][7:]+".blob");p.write_bytes(b"x"+g[1:])
        with self.assertRaises(ValueError):self.inspect(pin)
        p.write_bytes(g[:-1]);
        with self.assertRaises(ValueError):self.inspect(pin)
        bad=self.blob(g[:-1],GZIP,".blob")
        with self.assertRaises(EOFError):self.inspect(self.stage([bad],[digest(a)]))
        with self.assertRaisesRegex(ValueError,"budget"):diffid(g,GZIP,len(a)-1)

    def test_cli_exit_codes_and_order_roster(self):
        a=archive(b"fixture");l=self.blob(gzip.compress(a),GZIP,".blob")
        def run(pin):
            return subprocess.run([sys.executable,"-S","-B","-m","packreceipt","oci-layer-review",str(self.manifest),str(self.root),str(self.root),"--require-manifest-digest",pin],cwd=ROOT,capture_output=True).returncode
        self.assertEqual(run(self.stage([l],[digest(a)])),0)
        self.assertEqual(run(self.stage([l],[digest(b"wrong")])),1)
        self.assertEqual(run(self.stage([l],[])),2)
        self.assertEqual(run("sha256:"+"0"*64),2)

if __name__=="__main__":unittest.main()
