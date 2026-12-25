"""Actual git archive delivery of a fictional gitlink. No clone or network."""
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest

from examples.directory_review import review
from packreceipt.core import compare, scan

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(shutil.which("git"), "requires actual Git")
class GitlinkArchiveReplayTests(unittest.TestCase):
    def git(self, cwd, *args):
        proc = subprocess.run(["git", *args], cwd=cwd, capture_output=True, check=True)
        return proc.stdout

    def commit(self, cwd):
        self.git(cwd, "-c", "user.name=Fixture",
                 "-c", "user.email=fixture@example.invalid",
                 "commit", "-qm", "synthetic fixture")
        return self.git(cwd, "rev-parse", "HEAD").decode().strip()

    def extract_fixture(self, archive, output, names):
        # Read only the fixture's predeclared directory and regular file entries.
        # No archive supplied by another party is accepted.
        with tarfile.open(archive) as tar:
            self.assertEqual({member.name.rstrip("/") for member in tar}, names)
            for member in tar.getmembers():
                path = output / member.name
                if member.isdir():
                    path.mkdir(parents=True, exist_ok=True)
                else:
                    self.assertTrue(member.isfile())
                    path.parent.mkdir(parents=True, exist_ok=True)
                    with tar.extractfile(member) as src:
                        path.write_bytes(src.read())

    def test_directory_exists_but_child_is_missing_or_wrong_revision(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td).resolve()
            child, parent = root / "child", root / "parent"
            child.mkdir(); parent.mkdir()
            self.git(child, "init", "-q")
            resource = child / "settings.txt"
            resource.write_text("resource payload\n", encoding="utf-8")
            self.git(child, "add", "settings.txt")
            pin = self.commit(child)
            resource.write_text("resource altered\n", encoding="utf-8")
            self.git(child, "add", "settings.txt")
            wrong = self.commit(child)
            self.assertNotEqual(pin, wrong)

            self.git(parent, "init", "-q")
            (parent / "README.md").write_text("Parent app\n", encoding="utf-8")
            (parent / ".gitmodules").write_text(
                '[submodule "vendor/module"]\n\tpath = vendor/module\n\turl = ../child\n',
                encoding="utf-8")
            self.git(parent, "add", "README.md", ".gitmodules")
            self.git(parent, "update-index", "--add", "--cacheinfo",
                     f"160000,{pin},vendor/module")
            self.commit(parent)
            tree = self.git(parent, "ls-tree", "-r", "HEAD").decode()
            self.assertIn(f"160000 commit {pin}\tvendor/module", tree)

            parent_tar = root / "parent.tar"
            parent_tar.write_bytes(self.git(parent, "archive", "--format=tar", "HEAD"))
            for mode in ("plain", "complete", "wrong"):
                output = root / mode
                output.mkdir()
                self.extract_fixture(parent_tar, output,
                                     {".gitmodules", "README.md", "vendor", "vendor/module"})
                self.assertEqual(review(output, ["vendor/module"])["review_count"], 0)
                if mode != "plain":
                    child_tar = root / f"{mode}.tar"
                    child_tar.write_bytes(self.git(child, "archive", "--format=tar",
                                                   pin if mode == "complete" else wrong))
                    self.extract_fixture(child_tar, output / "vendor/module", {"settings.txt"})

            approved = scan(root / "complete")
            missing = compare(approved, scan(root / "plain"))
            different = compare(approved, scan(root / "wrong"))
            complete = compare(approved, scan(root / "complete"))
            self.assertEqual(missing["counts"]["removed"], 1)
            self.assertEqual(different["counts"]["modified"], 1)
            self.assertEqual(complete["counts"]["unchanged"], 3)
            for result, status in [(missing, "removed"), (different, "modified")]:
                self.assertFalse(result["matches"])
                bad = [row for row in result["files"] if row["status"] == status]
                self.assertEqual(len(bad), 1)
                self.assertEqual(bad[0]["before"]["path"], "vendor/module/settings.txt")
            self.assertEqual(different["before"]["bytes"], different["after"]["bytes"])
            self.assertTrue(complete["matches"])

            receipt = root / "approved.json"
            subprocess.run([sys.executable, "-m", "packreceipt", "scan",
                            str(root / "complete"), "--out", str(receipt)],
                           cwd=ROOT, check=True, capture_output=True)
            for mode, expected in [("plain", 1), ("wrong", 1), ("complete", 0)]:
                proc = subprocess.run(
                    [sys.executable, "-m", "packreceipt", "verify", str(receipt),
                     str(root / mode), "--html", str(root / f"{mode}.html")],
                    cwd=ROOT, capture_output=True)
                self.assertEqual(proc.returncode, expected, proc.stderr)
