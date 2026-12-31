"""Human status encoding must not change local receipt delivery verdicts."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


class StatusEncodingTest(unittest.TestCase):
    def test_scan_verify_compare_and_error_do_not_depend_on_console_encoding(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            original = root / "交付 A"
            receiver = root / "交付 B"
            original.mkdir()
            receiver.mkdir()
            for folder in (original, receiver):
                (folder / "中文.txt").write_bytes(b"invented")
            for encoding in ("ascii", "cp1252", "utf-8"):
                with self.subTest(encoding=encoding):
                    env = dict(os.environ, PYTHONIOENCODING=encoding)
                    def run(*args):
                        return subprocess.run([sys.executable, "-S", "-B", "-m", "packreceipt", *map(str,args)],
                                              env=env, capture_output=True, check=False)
                    folder = root / encoding
                    folder.mkdir()
                    manifest = folder / "清单.json"
                    scan = run("scan", original, "--out", manifest)
                    self.assertEqual(scan.returncode, 0, scan.stderr)
                    self.assertEqual(json.loads(manifest.read_bytes())["files"][0]["path"], "中文.txt")
                    pin = hashlib.sha256(manifest.read_bytes()).hexdigest()
                    if encoding == "utf-8":
                        self.assertIn("清单".encode(), scan.stdout)
                    else:
                        self.assertIn(b"\\u6e05\\u5355", scan.stdout)
                    html = folder / "报告.html"
                    data = folder / "报告.json"
                    verify = run("verify", manifest, receiver, "--require-manifest-sha256", pin,
                                 "--html", html, "--json", data)
                    self.assertEqual(verify.returncode, 0, verify.stderr)
                    self.assertTrue(json.loads(data.read_bytes())["matches"])
                    self.assertTrue(html.is_file())
                    (receiver / "中文.txt").write_bytes(b"changed")
                    changed = run("verify", manifest, receiver, "--require-manifest-sha256", pin,
                                  "--html", folder / "变化.html", "--json", folder / "变化.json")
                    self.assertEqual(changed.returncode, 1, changed.stderr)
                    self.assertFalse(json.loads((folder / "变化.json").read_bytes())["matches"])
                    (receiver / "中文.txt").write_bytes(b"invented")
                    compare = run("compare", manifest, manifest, "--html", folder / "比对.html")
                    self.assertEqual(compare.returncode, 0, compare.stderr)
                    refused = run("scan", original, "--out", manifest)
                    self.assertEqual(refused.returncode, 2, refused.stderr)
                    self.assertTrue(refused.stderr)
                    self.assertEqual(hashlib.sha256(manifest.read_bytes()).hexdigest(), pin)


if __name__ == "__main__":
    unittest.main()
