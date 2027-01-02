"""Compare independent verifier to real NumPy / Safetensors files."""
import hashlib
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

import numpy as np
from safetensors.numpy import save_file
from examples.npy_safetensors_verify import verify


SCRIPT = Path(__file__).with_name("npy_safetensors_verify.py")


class Verify(unittest.TestCase):
    def test_matrix(self):
        with tempfile.TemporaryDirectory() as directory:
            d = Path(directory)
            src, dst = d / "input.npy", d / "output.safetensors"
            for dtype in ("<i2", "<i4", "<i8", "<f4", "<f8", ">i2", ">i4", ">i8", ">f4", ">f8"):
                for a in (np.arange(24, dtype=dtype).reshape(2, 3, 4),
                          np.asfortranarray(np.arange(24, dtype=dtype).reshape(2, 3, 4)),
                          np.array(-7, dtype=dtype), np.empty((2, 0, 3), dtype=dtype)):
                    for version in ((1, 0), (2, 0)):
                        with src.open("wb") as f:
                            np.lib.format.write_array(f, a, version=version, allow_pickle=False)
                        raw = src.read_bytes()
                        pin = hashlib.sha256(raw).hexdigest()
                        normal = np.array(a, dtype=a.dtype.newbyteorder("<"), order="C", copy=True)
                        save_file({"values": normal}, dst)
                        self.assertTrue(verify(src, dst, pin)["accepted"])
                        wrong = normal.copy()
                        if wrong.size:
                            wrong.flat[0] += 1
                        else:
                            wrong = np.empty((0, 3), dtype=normal.dtype)
                        save_file({"values": wrong}, dst)
                        self.assertFalse(verify(src, dst, pin)["accepted"])
                        self.assertEqual(src.read_bytes(), raw)

    def test_cli_without_site_packages(self):
        with tempfile.TemporaryDirectory() as directory:
            d = Path(directory)
            src, dst = d / "input.npy", d / "output.safetensors"
            a = np.asfortranarray(np.array([[-0.0, 1.25], [3.5, -2.5]], dtype=">f4"))
            np.save(src, a)
            pin = hashlib.sha256(src.read_bytes()).hexdigest()
            normal = np.array(a, dtype="<f4", order="C")
            save_file({"values": normal}, dst)
            cmd = [sys.executable, "-I", "-S", str(SCRIPT), str(src), str(dst), "--source-sha256", pin]
            self.assertEqual(subprocess.run(cmd, capture_output=True).returncode, 0)
            normal[0, 0] = 0.0
            save_file({"values": normal}, dst)
            self.assertEqual(subprocess.run(cmd, capture_output=True).returncode, 1)
            self.assertEqual(subprocess.run(cmd[:-1] + ["0"*64], capture_output=True).returncode, 2)
            dst.write_bytes(dst.read_bytes() + b"x")
            self.assertEqual(subprocess.run(cmd, capture_output=True).returncode, 2)
            np.save(src, np.array([np.inf], dtype="<f4"))
            self.assertEqual(subprocess.run(cmd[:-1] + [hashlib.sha256(src.read_bytes()).hexdigest()],
                                            capture_output=True).returncode, 2)

    def test_fixed_download_kit(self):
        folder = SCRIPT.parent
        demo = folder / "npy-receipt-demo"
        files = {p.name: p.read_bytes() for p in demo.iterdir() if p.is_file()}
        files[SCRIPT.name] = SCRIPT.read_bytes()
        files["LICENSE"] = (folder.parent / "LICENSE").read_bytes()
        archive = folder / "npy-safetensors-receipt.zip"
        self.assertEqual(hashlib.sha256(archive.read_bytes()).hexdigest(),
                         "66099103d999422564c0ca4c9c6d76b194130b5486a3127d6f428934e40e9604")
        with tempfile.TemporaryDirectory() as directory, zipfile.ZipFile(archive) as z:
            self.assertEqual(sorted(z.namelist()), sorted(files))
            for name, data in files.items():
                self.assertEqual(z.read(name), data)
            z.extractall(directory)
            d = Path(directory)
            pin = "e10a1e3f4686213832978e8ffb55da631f2e9dff4888433810786ca0aa494454"
            for name, code in (("correct.safetensors", 0), ("wrong.safetensors", 1)):
                r = subprocess.run([sys.executable, "-I", "-S", str(d / SCRIPT.name),
                                    str(d / "source.npy"), str(d / name), "--source-sha256", pin],
                                   cwd=d, capture_output=True)
                self.assertEqual(r.returncode, code, r.stderr)
            self.assertEqual({p.name: p.read_bytes() for p in d.iterdir()}, files)
