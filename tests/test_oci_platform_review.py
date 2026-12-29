import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from packreceipt.oci_platform_review import review

IDX="application/vnd.oci.image.index.v1+json"
MAN="application/vnd.oci.image.manifest.v1+json"
CFG="application/vnd.oci.image.config.v1+json"
ROOT=Path(__file__).resolve().parents[1]


def raw(obj): return json.dumps(obj,sort_keys=True,separators=(",",":")).encode()
def digest(data): return "sha256:"+hashlib.sha256(data).hexdigest()


class OciPlatformTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory(); self.addCleanup(temp.cleanup);self.root=Path(temp.name)
        self.index=self.root/"index.json"

    def blob(self,obj,media):
        data=raw(obj);d=digest(data);(self.root/(d[7:]+".json")).write_bytes(data)
        return {"digest":d,"size":len(data),"mediaType":media}

    def image(self,advertised,cfg):
        c=self.blob(cfg,CFG)
        m=self.blob({"schemaVersion":2,"mediaType":MAN,"config":c,"layers":[]},MAN)
        return dict(m,platform=advertised)

    def write(self,entries):
        data=raw({"schemaVersion":2,"mediaType":IDX,"manifests":entries});self.index.write_bytes(data);return digest(data)

    def test_native_metadata_identity_mismatch_even_with_all_hashes_valid(self):
        amd={"os":"linux","architecture":"amd64"};arm={"os":"linux","architecture":"arm64","variant":"v8"}
        entries=[self.image(amd,amd),self.image(amd,arm),self.image(arm,{"os":"linux","architecture":"arm64"}),
                 self.image(arm,dict(arm,variant="v9")),self.image(arm,arm)]
        result=review(self.index,self.root,self.write(entries))
        self.assertEqual([x["status"] for x in result["rows"]],["match","mismatch","variant_unproven","mismatch","match"])
        self.assertFalse(result["matched"]);self.assertFalse(result["layers_verified"])

    def test_attestation_explicit_exclusion_not_proof(self):
        amd={"os":"linux","architecture":"amd64"}; valid=self.image(amd,amd)
        attest=dict(valid,platform={"os":"unknown","architecture":"unknown"},annotations={"vnd.docker.reference.type":"attestation-manifest"})
        receipt=review(self.index,self.root,self.write([valid,attest]))
        self.assertTrue(receipt["matched"]);self.assertEqual(receipt["excluded_attestations"],1)
        with self.assertRaises(ValueError):review(self.index,self.root,self.write([attest]))
        with self.assertRaises(ValueError):review(self.index,self.root,self.write([valid,dict(attest,annotations={})]))

    def test_size_digest_and_missing_fail_closed(self):
        amd={"os":"linux","architecture":"amd64"}; d=self.image(amd,amd)
        with self.assertRaises(ValueError):review(self.index,self.root,self.write([dict(d,size=d["size"]+1)]))
        pin=self.write([d]);p=self.root/(d["digest"][7:]+".json");orig=p.read_bytes();p.write_bytes(orig+b" ")
        with self.assertRaises(ValueError):review(self.index,self.root,pin)
        p.unlink()
        with self.assertRaises(OSError):review(self.index,self.root,pin)

    def test_cli_exit_codes_match_mismatch_unpinned(self):
        amd={"os":"linux","architecture":"amd64"};arm={"os":"linux","architecture":"arm64"}
        def run(pin):
            return subprocess.run([sys.executable,"-S","-B","-m","packreceipt","oci-platform-review",
                str(self.index),str(self.root),"--require-index-digest",pin],cwd=ROOT,capture_output=True)
        pin=self.write([self.image(amd,amd)])
        self.assertEqual(run(pin).returncode,0);self.assertEqual(run("sha256:"+"0"*64).returncode,2)
        pin=self.write([self.image(amd,arm)])
        self.assertEqual(run(pin).returncode,1)

if __name__=="__main__":unittest.main()
