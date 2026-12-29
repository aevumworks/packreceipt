import json
import os
import subprocess
import sys
from pathlib import Path
import tempfile
import unittest
from examples.file_link_group_review import review
from examples.file_identity_review import review as pairs
from packreceipt.core import ReceiptError


@unittest.skipUnless(os.name == "posix", "requires POSIX file identity")
class LinkGroups(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name).resolve()
        self.root = self.base / "root"
        self.root.mkdir()
        self.groups = [["a", "b"], ["c"]]
        (self.root / "a").write_bytes(b"same")
        os.link(self.root / "a", self.root / "b")
        (self.root / "c").write_bytes(b"same")

    def test_unlisted_external_alias(self):
        self.assertTrue(review(self.root, self.groups, closed=True)["matched"])
        os.link(self.root / "a", self.base / "external")
        self.assertEqual(pairs(self.root, [
            {"paths": ["a", "b"], "relation": "same"},
            {"paths": ["a", "c"], "relation": "distinct"},
            {"paths": ["b", "c"], "relation": "distinct"},
        ])["review_count"], 0)
        result = review(self.root, self.groups, closed=True)
        self.assertFalse(result["matched"])
        self.assertEqual(result["unlisted_links"], [{"paths": ["a", "b"], "unlisted_link_count": 1}])
        self.assertTrue(review(self.root, self.groups)["matched"])
        (self.base / "external").write_bytes(b"edited")
        self.assertEqual((self.root / "b").read_bytes(), b"edited")
        self.assertEqual((self.root / "c").read_bytes(), b"same")

    def test_split_merge_missing(self):
        (self.root / "b").unlink()
        os.link(self.root / "c", self.root / "b")
        result = review(self.root, self.groups, closed=True)
        self.assertFalse(result["matched"])
        self.assertEqual(result["split_group_indices"], [0])
        self.assertEqual(result["merged_path_groups"], [["b", "c"]])
        (self.root / "b").unlink()
        self.assertEqual(review(self.root, self.groups)["missing_paths"], ["b"])

    def test_scalable_roster(self):
        groups = []
        for i in range(64):
            group = [f"f{i}-{j}" for j in range(4)]
            (self.root / group[0]).write_bytes(b"same")
            for path in group[1:]:
                os.link(self.root / group[0], self.root / path)
            groups.append(group)
        result = review(self.root, groups, closed=True)
        self.assertTrue(result["matched"])
        self.assertEqual((result["declared_paths"], result["observed_groups"]), (256, 64))
        self.assertEqual(256 * 255 // 2, 32640)

    def test_cli_and_byte_manifest(self):
        manifest = self.base / "manifest.json"
        contract = self.base / "groups.json"
        contract.write_text(json.dumps(self.groups))
        def run(*args):
            return subprocess.run([sys.executable, "-B", "-m", *args],
                                  capture_output=True, text=True)
        self.assertEqual(run("packreceipt", "scan", str(self.root), "--out",
                             str(manifest)).returncode, 0)
        os.link(self.root / "a", self.base / "outside")
        self.assertEqual(run("packreceipt", "verify", str(manifest), str(self.root),
                             "--html", str(self.base / "receipt.html")).returncode, 0)
        args = ("examples.file_link_group_review", str(self.root), str(contract))
        self.assertEqual(run(*args).returncode, 0)
        failed = run(*args, "--closed")
        self.assertEqual(failed.returncode, 1)
        self.assertEqual(json.loads(failed.stdout)["unlisted_links"][0]["unlisted_link_count"], 1)
        contract.write_text("[[]]")
        self.assertEqual(run(*args, "--closed").returncode, 2)

    def test_invalid_and_symbolic(self):
        for bad in [[], [[]], [["a"], ["a"]], [["../escape"]]]:
            with self.assertRaises(ReceiptError):
                review(self.root, bad)
        (self.root / "s").symlink_to("a")
        with self.assertRaises(ReceiptError):
            review(self.root, [["s"]])


if __name__ == "__main__":
    unittest.main()
