import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from packreceipt.npm_bin_review import inspect
@unittest.skipUnless(os.name=="posix","POSIX symlink")
class NpmBinTests(unittest.TestCase):
    def test_exact_link_and_hash(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);p=root/"node_modules/own";p.mkdir(parents=True)
            b=root/"node_modules/.bin";b.mkdir()
            (root/"package.json").write_text('{"dependencies":{"own":"1"}}')
            (p/"package.json").write_text('{"bin":{"cli":"./bin.js"}}')
            (p/"bin.js").write_bytes(b"approved")
            contract=dict(package="own",bin="cli",path="bin.js",sha256=hashlib.sha256(b"approved").hexdigest())
            path=root/"contract.json";raw=json.dumps(contract).encode();path.write_bytes(raw)
            link=b/"cli";link.symlink_to("../own/bin.js")
            self.assertTrue(inspect(root,contract)["matched"])
            cmd=[sys.executable,"-B","-m","packreceipt","npm-bin-review",str(root),str(path),"--require-contract-sha256",hashlib.sha256(raw).hexdigest()]
            self.assertEqual(subprocess.run(cmd,capture_output=True).returncode,0)
            link.unlink();link.symlink_to("../different/bin.js")
            self.assertFalse(inspect(root,contract)["selected_link_matches"])
            self.assertEqual(subprocess.run(cmd,capture_output=True).returncode,1)
            self.assertEqual(subprocess.run(cmd[:-1]+["0"*64],capture_output=True).returncode,2)
            link.unlink();link.symlink_to("../missing/../own/bin.js")
            self.assertFalse(inspect(root,contract)["selected_link_matches"])
            link.unlink();link.symlink_to("../own/bin.js");(p/"bin.js").write_bytes(b"changed")
            self.assertFalse(inspect(root,contract)["approved_file_sha256_matches"])
            (p/"bin.js").unlink();(p/"bin.js").symlink_to("/nonexistent")
            with self.assertRaises(ValueError):inspect(root,contract)
if __name__=="__main__":unittest.main()
