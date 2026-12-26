"""Receiver-side pin checks the bytes parsed, rather than a second file read."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from packreceipt.core import ReceiptError, load_manifest, scan

class ManifestPinTests(unittest.TestCase):
    def test_native_cli_stale_receipt_and_equal_size_revision(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp).resolve()
            received = base / "received"
            received.mkdir()
            f = received / "payload.json"
            f.write_bytes(b"{}")
            approved = base / "approved.json"
            approved.write_text(json.dumps(scan(received, "approved")), encoding="utf-8")
            pin = hashlib.sha256(approved.read_bytes()).hexdigest()
            f.write_bytes(b"[]")
            stale = base / "stale.json"
            stale.write_text(json.dumps(scan(received, "stale")), encoding="utf-8")
            def verify(receipt, name, *flags):
                html, report = base / (name + ".html"), base / (name + ".json")
                proc = subprocess.run([sys.executable, "-m", "packreceipt", "verify",
                    str(receipt), str(received), "--html", str(html), "--json", str(report), *flags],
                    capture_output=True, text=True, encoding="utf-8", errors="replace")
                return proc, html, report
            proc, html, report = verify(stale, "unpinned")
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertTrue(json.loads(report.read_text(encoding="utf-8"))["matches"])
            html.write_bytes(b"existing report")
            report.write_bytes(b"existing JSON")
            proc, html, report = verify(stale, "unpinned", "--require-manifest-sha256", pin, "--force")
            self.assertEqual(proc.returncode, 2, proc.stderr)
            self.assertEqual(html.read_bytes(), b"existing report")
            self.assertEqual(report.read_bytes(), b"existing JSON")
            proc, html, report = verify(approved, "wrong", "--require-manifest-sha256", pin)
            self.assertEqual(proc.returncode, 1, proc.stderr)
            self.assertEqual(json.loads(report.read_text(encoding="utf-8"))["verified_manifest_sha256"], pin)
            f.write_bytes(b"{}")
            proc, html, report = verify(approved, "correct", "--require-manifest-sha256", pin)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn(pin, html.read_text(encoding="utf-8"))
            result = json.loads(report.read_text(encoding="utf-8"))
            self.assertTrue(result["matches"])
            self.assertEqual(result["verified_manifest_sha256"], pin)
            bom = base / "bom.json"
            bom.write_bytes(b"\xef\xbb\xbf" + approved.read_bytes())
            proc, html, report = verify(bom, "same-semantics", "--require-manifest-sha256", pin)
            self.assertEqual(proc.returncode, 2, proc.stderr)
            self.assertFalse(html.exists())
            self.assertFalse(report.exists())
            proc, html, report = verify(approved, "bad-digest", "--require-manifest-sha256", pin.upper())
            self.assertEqual(proc.returncode, 2, proc.stderr)
            self.assertFalse(html.exists())
            self.assertEqual(f.read_bytes(), b"{}")

    def test_pin_and_json_are_read_from_one_snapshot(self):
        manifest = {"schema":"packreceipt.manifest.v1","algorithm":"sha256","label":"x","files":[]}
        raw = json.dumps(manifest).encode()
        digest = hashlib.sha256(raw).hexdigest()
        with patch.object(Path, "read_bytes", side_effect=[raw, b"{}"]) as read:
            self.assertEqual(load_manifest(Path("unused"), expected_sha256=digest), manifest)
            self.assertEqual(read.call_count, 1)
        with patch.object(Path, "read_bytes", return_value=b"{}"):
            with self.assertRaisesRegex(ReceiptError, "SHA-256"):
                load_manifest(Path("unused"), expected_sha256=digest)
        with patch.object(Path, "read_bytes") as read:
            with self.assertRaises(ReceiptError):
                load_manifest(Path("unused"), expected_sha256="bad")
            read.assert_not_called()
