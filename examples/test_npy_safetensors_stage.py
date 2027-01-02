"""Real file controls for the trusted NPY staging profile."""
import hashlib
import tempfile
import unittest
from pathlib import Path

import numpy as np
from safetensors.numpy import load_file
from examples.npy_safetensors_stage import stage


class Stage(unittest.TestCase):
    def test_real_files(self):
        with tempfile.TemporaryDirectory() as directory:
            d = Path(directory)
            for dtype in ("<i2", "<i4", "<i8", "<f4", "<f8", ">i4", ">f4"):
                for label, a in (
                    ("C", np.arange(12, dtype=dtype).reshape(3, 4)),
                    ("F", np.asfortranarray(np.arange(12, dtype=dtype).reshape(3, 4))),
                    ("scalar", np.array(-7, dtype=dtype)),
                    ("empty", np.empty((0, 3), dtype=dtype)),
                ):
                    with self.subTest(dtype=dtype, label=label):
                        src = d / "input.npy"
                        dst = d / "output.safetensors"
                        np.save(src, a, allow_pickle=False)
                        raw = src.read_bytes()
                        sha = hashlib.sha256(raw).hexdigest()
                        r = stage(src, dst, sha)
                        self.assertTrue(r["accepted"])
                        self.assertEqual(src.read_bytes(), raw)
                        b = load_file(dst)["values"]
                        self.assertEqual(b.shape, a.shape)
                        self.assertEqual(b.tolist(), a.tolist())
                        output = dst.read_bytes()
                        with self.assertRaises(FileExistsError):
                            stage(src, dst, sha)
                        self.assertEqual(dst.read_bytes(), output)
                        dst.unlink()

    def test_refuse(self):
        with tempfile.TemporaryDirectory() as directory:
            d = Path(directory)
            src = d / "input.npy"
            dst = d / "output.safetensors"
            for a in (np.array([np.nan]), np.array(["hello"]), np.array([{}], dtype=object)):
                np.save(src, a)
                raw = src.read_bytes()
                with self.assertRaises(ValueError):
                    stage(src, dst, hashlib.sha256(raw).hexdigest())
                self.assertFalse(dst.exists())
                self.assertEqual(src.read_bytes(), raw)
            np.save(src, np.array([1]))
            with self.assertRaises(ValueError):
                stage(src, dst, "0" * 64)
            self.assertFalse(dst.exists())

    def test_signed_zero_and_trailing_bytes(self):
        with tempfile.TemporaryDirectory() as directory:
            d = Path(directory)
            src = d / "input.npy"
            dst = d / "output.safetensors"
            a = np.array([-0., 0.], dtype=">f4")
            np.save(src, a)
            raw = src.read_bytes()
            stage(src, dst, hashlib.sha256(raw).hexdigest())
            self.assertEqual(np.signbit(load_file(dst)["values"]).tolist(), [True, False])
            dst.unlink()
            src.write_bytes(raw + b"extra")
            with self.assertRaises(ValueError):
                stage(src, dst, hashlib.sha256(src.read_bytes()).hexdigest())
            self.assertFalse(dst.exists())
