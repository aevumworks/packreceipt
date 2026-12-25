import json
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import warnings
from zipfile import ZipFile, ZIP_DEFLATED

from examples.zip_manifest_review import compare
from packreceipt.core import ReceiptError, scan

ROOT = Path(__file__).resolve().parents[1]


class ZipManifestReviewTest(unittest.TestCase):
    def test_real_zip_handoff(self):
        with TemporaryDirectory() as td:
            root = Path(td)
            source = root / "approved"
            (source / "images").mkdir(parents=True)
            (source / "report.txt").write_bytes(b"approved")
            (source / "images" / "图.txt").write_bytes(b"image-data")
            approved = scan(source)
            for name, content, expected in (
                ("complete", [("report.txt", b"approved"), ("images/图.txt", b"image-data")], []),
                ("missing", [("report.txt", b"approved")], [{"path": "images/图.txt", "status": "missing"}]),
                ("wrong", [("report.txt", b"rejected"), ("images/图.txt", b"image-data")], [{"path": "report.txt", "status": "digest_mismatch"}]),
                ("size", [("report.txt", b"short"), ("images/图.txt", b"image-data")], [{"path": "report.txt", "status": "size_mismatch"}]),
                ("extra", [("report.txt", b"approved"), ("images/图.txt", b"image-data"), ("note.txt", b"extra")], [{"path": "note.txt", "status": "unexpected"}]),
            ):
                with self.subTest(name=name):
                    archive = root / f"{name}.zip"
                    with ZipFile(archive, "w", ZIP_DEFLATED) as z:
                        for p, data in content:
                            z.writestr(p, data)
                    with ZipFile(archive) as z:
                        self.assertIsNone(z.testzip())
                    before = archive.read_bytes()
                    result = compare(approved, archive)
                    self.assertEqual(result["issues"], expected)
                    self.assertEqual(result["matched"], not expected)
                    self.assertEqual(archive.read_bytes(), before)
            receipt = root / "approved.json"
            receipt.write_text(json.dumps(approved), encoding="utf-8")
            for name, code in (("complete", 0), ("wrong", 1), ("missing", 1), ("absent", 2)):
                r = subprocess.run([sys.executable, "-m", "examples.zip_manifest_review",
                                    str(receipt), str(root / f"{name}.zip")],
                                   cwd=ROOT, capture_output=True)
                self.assertEqual(r.returncode, code, r.stderr)

    def test_duplicate_member_is_not_a_unique_delivery(self):
        with TemporaryDirectory() as td:
            root = Path(td)
            source = root / "approved"
            source.mkdir()
            (source / "notes.txt").write_bytes(b"version-one")
            archive = root / "duplicates.zip"
            # Fictional ordinary text only: duplicate entries are ambiguous,
            # even when every internal CRC is valid. Do not extract them.
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", UserWarning)
                with ZipFile(archive, "w") as z:
                    z.writestr("notes.txt", b"version-one")
                    z.writestr("notes.txt", b"version-two")
            with ZipFile(archive) as z:
                # Check CRC per concrete entry, never resolve ambiguous names.
                self.assertEqual(len([z.read(i) for i in z.infolist()]), 2)
            with self.assertRaisesRegex(ReceiptError, "duplicate"):
                compare(scan(source), archive)

    @unittest.skipUnless(shutil.which("git"), "requires Git")
    def test_actual_git_archive(self):
        with TemporaryDirectory() as td:
            root = Path(td)
            expect, repo = root / "approved", root / "repo"
            expect.mkdir()
            (expect / "assets").mkdir()
            (expect / "assets" / "图.txt").write_bytes(b"image")
            (expect / "report.txt").write_bytes(b"report")
            shutil.copytree(expect, repo)
            def git(*args):
                return subprocess.check_output(["git", "-C", str(repo), *args],
                                               stderr=subprocess.PIPE)
            git("init", "-q")
            git("add", "report.txt", "assets")
            git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                "commit", "-qm", "fixture")
            archive = root / "source.zip"
            archive.write_bytes(git("archive", "--format=zip", "HEAD"))
            with ZipFile(archive) as z:
                self.assertIsNone(z.testzip())
                self.assertIn("assets/", z.namelist())
            result = compare(scan(expect), archive)
            self.assertTrue(result["matched"])
            self.assertEqual(result["members_hashed"], 2)
