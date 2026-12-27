import importlib.util
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import warnings
from zipfile import ZipFile

from examples.npz_namespace_review import BudgetedReader, MAX_METADATA_READ, review


class NamespaceReviewTests(unittest.TestCase):
    def test_member_metadata_scope_and_duplicates(self):
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / "fixture.npz"
            def build(names):
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore", UserWarning)
                    with ZipFile(archive, "w") as z:
                        for name in names:
                            z.writestr(name, b"not an array")
            for names in (["weight.npy", "bias.npy"], ["权重.npy", "café.npy"]):
                build(names)
                result = review(archive)
                self.assertTrue(result["matched"])
                self.assertFalse(result["payload_checked"])
            for names in (["weight.npy", "weight.npy.npy"], ["weight.npy.npy", "weight.npy"]):
                build(names)
                result = review(archive)
                self.assertFalse(result["matched"])
                self.assertEqual(result["raw_alias_conflicts"],
                                 [{"key": "weight.npy", "intended_member": "weight.npy.npy",
                                   "raw_alias": "weight.npy"}])
            build(["weight.npy", "weight.npy"])
            self.assertEqual(review(archive)["duplicate_members"],
                             [{"member": "weight.npy", "count": 2}])
            proc = subprocess.run([sys.executable, "-m", "examples.npz_namespace_review",
                                   str(archive)], capture_output=True)
            self.assertEqual(proc.returncode, 1)
            self.assertFalse(json.loads(proc.stdout)["matched"])
            for names in ([], ["metadata.json"], [".npy"], ["directory/"]):
                build(names)
                with self.assertRaises(ValueError):
                    review(archive)
            archive.write_bytes(b"not a zip")
            proc = subprocess.run([sys.executable, "-m", "examples.npz_namespace_review",
                                   str(archive)], capture_output=True)
            self.assertEqual(proc.returncode, 2)
            # A metadata budget rejects a requested read before allocation.
            limited = BudgetedReader(io.BytesIO(b"abcde"), 5, budget=3)
            self.assertEqual(limited.read(2), b"ab")
            with self.assertRaises(ValueError):
                limited.read()
            self.assertEqual(limited.tell(), 2)
            self.assertEqual(limited.read_bytes, 2)

    def test_large_real_zip_member_and_oversize_directory(self):
        import zipfile
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / "large.npz"
            # Native ZIP writer streams a large member in bounded chunks.
            # The payload is intentionally not an NPY array.
            with ZipFile(archive, "w") as z:
                with z.open("weight.npy", "w", force_zip64=True) as out:
                    for _ in range(65):
                        out.write(b"x" * (1024 * 1024))
            self.assertGreater(archive.stat().st_size, 64 * 1024 * 1024)
            report = review(archive)
            self.assertTrue(report["matched"])
            self.assertLess(report["metadata_bytes_read"], 128 * 1024)
            # Exercise the actual ZIP64 end-of-central-directory path too,
            # without requiring multi-gigabyte test fixtures.
            from unittest.mock import patch
            with patch.object(zipfile, "ZIP64_LIMIT", 100):
                with ZipFile(archive, "w") as z:
                    z.writestr("weight.npy", b"x" * 200)
                self.assertIn(b"PK\x06\x06", archive.read_bytes())
                self.assertTrue(review(archive)["matched"])
            # A genuine central directory above the byte budget is
            # rejected before ZipFile can allocate/read that directory.
            with ZipFile(archive, "w") as z:
                for n in range(140):
                    info = zipfile.ZipInfo(f"array{n}.npy")
                    info.comment = b"c" * 65535
                    z.writestr(info, b"")
            self.assertGreater(archive.stat().st_size, MAX_METADATA_READ)
            with self.assertRaisesRegex(ValueError, "metadata read budget"):
                review(archive)

    @unittest.skipUnless(importlib.util.find_spec("numpy"), "optional NumPy")
    def test_native_writer_loader_alias_and_duplicate(self):
        import numpy as np

        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / "fixture.npz"
            for writer in (np.savez, np.savez_compressed):
                for items in (
                    [("weight", np.array([11])), ("weight.npy", np.array([22]))],
                    [("weight.npy", np.array([22])), ("weight", np.array([11]))],
                ):
                    writer(archive, **dict(items))
                    with ZipFile(archive) as z:
                        self.assertEqual(set(z.namelist()), {"weight.npy", "weight.npy.npy"})
                        # Access each raw entry directly to establish independent payloads.
                        self.assertEqual(np.load(io.BytesIO(z.read("weight.npy")),
                                                 allow_pickle=False).tolist(), [11])
                        self.assertEqual(np.load(io.BytesIO(z.read("weight.npy.npy")),
                                                 allow_pickle=False).tolist(), [22])
                    with np.load(archive, allow_pickle=False) as bundle:
                        self.assertEqual(set(bundle.files), {"weight", "weight.npy"})
                        self.assertEqual(bundle["weight"].tolist(), [11])
                        self.assertEqual(bundle["weight.npy"].tolist(), [11])
                        self.assertEqual(bundle["weight.npy.npy"].tolist(), [22])
                    report = review(archive)
                    self.assertFalse(report["matched"])
                    self.assertEqual(len(report["raw_alias_conflicts"]), 1)
            np.savez(archive, weight=np.zeros(65 * 1024 * 1024, dtype=np.uint8))
            self.assertGreater(archive.stat().st_size, 64 * 1024 * 1024)
            large = review(archive)
            self.assertTrue(large["matched"])
            self.assertLess(large["metadata_bytes_read"], 128 * 1024)
            np.savez(archive, weight=np.array([11]), bias=np.array([22]))
            self.assertTrue(review(archive)["matched"])
            with np.load(archive, allow_pickle=False) as bundle:
                self.assertEqual(bundle["weight"].tolist(), [11])
                self.assertEqual(bundle["bias"].tolist(), [22])
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", UserWarning)
                with ZipFile(archive, "w") as z:
                    for n in (11, 22):
                        raw = io.BytesIO()
                        np.save(raw, np.array([n]), allow_pickle=False)
                        z.writestr("weight.npy", raw.getvalue())
            with np.load(archive, allow_pickle=False) as bundle:
                self.assertEqual(bundle.files, ["weight", "weight"])
                self.assertEqual(bundle["weight"].tolist(), [22])
            self.assertFalse(review(archive)["matched"])
