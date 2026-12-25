import json
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import warnings
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

from examples.zip_manifest_review import compare
from examples.git_tree_zip_review import tree_manifest, tree_inventory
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
            commit = git("rev-parse", "HEAD").decode("ascii").strip()
            self.assertEqual(tree_manifest(repo, commit)["files"], scan(expect)["files"])
            wrapped = root / "wrapped.zip"
            wrapped.write_bytes(git("archive", "--format=zip", "--prefix=source/", "HEAD"))
            self.assertTrue(compare(tree_manifest(repo, commit), wrapped,
                                    strip_prefix="source")["matched"])
            with self.assertRaises(ReceiptError):
                tree_manifest(repo, "HEAD")


    def test_explicit_single_root_prefix(self):
        with TemporaryDirectory() as td:
            root = Path(td)
            source = root / "approved"
            source.mkdir()
            (source / "note.txt").write_bytes(b"approved")
            approved = scan(source)
            archive = root / "wrapped.zip"
            with ZipFile(archive, "w") as z:
                z.writestr("delivery/", b"")
                z.writestr("delivery/note.txt", b"approved")
            self.assertFalse(compare(approved, archive)["matched"])
            self.assertTrue(compare(approved, archive, strip_prefix="delivery")["matched"])
            for wrong in ("wrong", "delivery/", "outer/inner"):
                with self.subTest(wrong=wrong), self.assertRaises(ReceiptError):
                    compare(approved, archive, strip_prefix=wrong)
            with ZipFile(archive, "a") as z:
                z.writestr("extra.txt", b"extra")
            with self.assertRaisesRegex(ReceiptError, "outside"):
                compare(approved, archive, strip_prefix="delivery")

    @unittest.skipUnless(shutil.which("git"), "requires Git")
    def test_archive_executable_metadata_independent_of_content(self):
        with TemporaryDirectory() as td:
            root = Path(td)
            repo = root / "repo"
            repo.mkdir()
            (repo / "entry.sh").write_bytes(b"#!/bin/sh\necho fixture\n")
            (repo / "notes.txt").write_bytes(b"fixture\n")

            def git(*args):
                return subprocess.check_output(["git", "-C", str(repo), *args],
                                               stderr=subprocess.PIPE)

            git("init", "-q")
            # This fixture isolates mode metadata, not host line-ending conversion.
            git("config", "core.autocrlf", "false")
            git("add", "entry.sh", "notes.txt")
            git("update-index", "--chmod=+x", "entry.sh")
            git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                "commit", "-qm", "fixture")
            commit = git("rev-parse", "HEAD").decode("ascii").strip()
            manifest, executables = tree_inventory(repo, commit)
            self.assertEqual(executables, {"entry.sh"})
            native = root / "native.zip"
            native.write_bytes(git("archive", "--format=zip", "--prefix=source/", commit))
            repacked = root / "repacked.zip"
            with ZipFile(native) as original, ZipFile(repacked, "w") as z:
                for name in ("entry.sh", "notes.txt"):
                    member = "source/" + name
                    info = ZipInfo(member)
                    info.create_system = 3
                    info.external_attr = 0o100644 << 16
                    z.writestr(info, original.read(member))
            for archive in (native, repacked):
                self.assertTrue(compare(manifest, archive, strip_prefix="source")["matched"])
            self.assertTrue(compare(manifest, native, strip_prefix="source",
                                    required_executables=executables)["matched"])
            result = compare(manifest, repacked, strip_prefix="source",
                             required_executables=executables)
            self.assertEqual(result["issues"],
                             [{"path": "entry.sh", "status": "executable_metadata_missing"}])
            for archive, code in ((native, 0), (repacked, 1)):
                before = archive.read_bytes()
                r = subprocess.run([sys.executable, "-m", "examples.git_tree_zip_review",
                                    str(repo), commit, str(archive), "--strip-prefix", "source",
                                    "--require-executables"], cwd=ROOT, capture_output=True)
                self.assertEqual(r.returncode, code, r.stderr)
                self.assertEqual(archive.read_bytes(), before)

            # Real Git archive can also apply text conversion. This is a
            # distinct content difference, not a failure of executable metadata.
            git("config", "core.autocrlf", "true")
            git("config", "core.eol", "crlf")
            converted = root / "converted.zip"
            converted.write_bytes(git("archive", "--format=zip", "--prefix=source/", commit))
            result = compare(manifest, converted, strip_prefix="source",
                             required_executables=executables)
            self.assertEqual(result["issues"], [
                {"path": "entry.sh", "status": "size_mismatch"},
                {"path": "notes.txt", "status": "size_mismatch"},
            ])

    @unittest.skipUnless(shutil.which("git"), "requires Git")
    def test_actual_git_export_attributes_need_independent_delivery_manifest(self):
        with TemporaryDirectory() as td:
            root = Path(td)
            repo = root / "repo"
            repo.mkdir()

            def git(*args):
                return subprocess.check_output(["git","-C",str(repo),*args],
                                               stderr=subprocess.PIPE)

            git("init","-q")
            git("config","core.autocrlf","false")
            source = {
                ".gitattributes": b"notes.txt export-ignore\nbuild.txt export-subst\n",
                "notes.txt": b"fictional additional notes\n",
                "build.txt": b"Commit $Format:%H$\n",
                "readme.txt": b"public example\n",
            }
            for name,data in source.items():
                (repo/name).write_bytes(data)
            git("add","--",*source)
            git("-c","user.name=Fixture","-c","user.email=fixture@example.invalid",
                "commit","-qm","fixture")
            commit=git("rev-parse","HEAD").decode("ascii").strip()
            archive=root/"source.zip"
            archive.write_bytes(git("archive","--format=zip",commit))
            before=archive.read_bytes()
            raw=compare(tree_manifest(repo,commit),archive)
            self.assertEqual(raw["issues"],[
                {"path":"build.txt","status":"size_mismatch"},
                {"path":"notes.txt","status":"missing"},
            ])

            # Independently approve the explicit export policy of this fixture,
            # not arbitrary attributes or a manifest generated from received ZIP.
            expected=root/"approved-export"
            expected.mkdir()
            (expected/".gitattributes").write_bytes(source[".gitattributes"])
            (expected/"build.txt").write_bytes(f"Commit {commit}\n".encode("ascii"))
            (expected/"readme.txt").write_bytes(source["readme.txt"])
            manifest=scan(expected)
            self.assertTrue(compare(manifest,archive)["matched"])
            with ZipFile(archive) as z:
                self.assertIsNone(z.testzip())
                self.assertEqual(set(z.namelist()),{".gitattributes","build.txt","readme.txt"})

            # A wrong equal-length revision string is still a different delivery.
            changed=root/"wrong-revision.zip"
            with ZipFile(changed,"w") as z:
                for name in (".gitattributes","build.txt","readme.txt"):
                    z.writestr(name,(expected/name).read_bytes() if name!="build.txt"
                                else b"Commit "+b"0"*40+b"\n")
            self.assertEqual(compare(manifest,changed)["issues"],[
                {"path":"build.txt","status":"digest_mismatch"}])
            self.assertEqual(archive.read_bytes(),before)
            self.assertEqual({name:(repo/name).read_bytes() for name in source},source)
