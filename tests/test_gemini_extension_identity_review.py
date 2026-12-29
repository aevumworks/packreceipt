import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from examples.gemini_extension_identity_review import review
from packreceipt.core import ReceiptError


class ExtensionIdentityTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        self.roster = [
            {"directory": "中文 directory", "name": "alpha", "version": "1.0.0"},
            {"directory": "my_ext", "name": "beta", "version": "1.0.0"},
        ]
        for row in self.roster:
            self.write(row["directory"], row["name"], row["version"])

    def write(self, directory, name, version):
        root = self.root / directory
        root.mkdir(exist_ok=True)
        (root / "gemini-extension.json").write_text(
            json.dumps({"name":name,"version":version}), encoding="utf-8")

    def test_directory_is_not_identity_and_duplicate_template(self):
        self.assertTrue(review(self.root, self.roster)["matches"])
        self.write("my_ext", "alpha", "1.0.0")
        r = review(self.root, self.roster)
        self.assertFalse(r["matches"])
        self.assertEqual(r["duplicate_identity_groups"], [["my_ext", "中文 directory"]])
        self.assertEqual(r["results"][1]["differences"], ["name_mismatch"])

    def test_invalid_literal_name_wrong_version_and_missing(self):
        self.write("my_ext", "my_ext", "2.0.0")
        r = review(self.root, self.roster)
        self.assertEqual(r["results"][1]["differences"], ["invalid_name", "version_mismatch"])
        (self.root/"my_ext"/"gemini-extension.json").unlink()
        self.assertEqual(review(self.root, self.roster)["results"][1]["differences"], ["missing_manifest"])

    def test_cli_tristate(self):
        contract = self.root/"approved.json"
        contract.write_text(json.dumps(self.roster), encoding="utf-8")
        args=[sys.executable,"-B","-m","examples.gemini_extension_identity_review",str(self.root),str(contract)]
        self.assertEqual(subprocess.run(args,capture_output=True).returncode,0)
        self.write("my_ext","alpha","1.0.0")
        self.assertEqual(subprocess.run(args,capture_output=True).returncode,1)
        (self.root/"my_ext"/"gemini-extension.json").write_text('{"name":"alpha","name":"beta"}')
        self.assertEqual(subprocess.run(args,capture_output=True).returncode,2)

    def test_repeated_approved_identity_and_invalid_path(self):
        for bad in ([*self.roster, self.roster[0]],
                    [dict(self.roster[0], directory="../outside")],
                    [dict(self.roster[0], name="bad_name")]):
            with self.assertRaises(ReceiptError):
                review(self.root,bad)


if __name__ == "__main__":
    unittest.main()
