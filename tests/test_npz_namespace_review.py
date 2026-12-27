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

from examples.npz_namespace_review import MAX_BYTES, review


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
            with archive.open("wb") as stream:
                stream.truncate(MAX_BYTES + 1)
            with self.assertRaises(ValueError):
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
