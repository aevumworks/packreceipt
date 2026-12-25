import hashlib
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from examples.lfs_payload_review import read_stable, review
from packreceipt.core import ReceiptError

ROOT = Path(__file__).resolve().parents[1]


def pointer_for(payload):
    return (b"version https://git-lfs.github.com/spec/v1\n"
            + f"oid sha256:{hashlib.sha256(payload).hexdigest()}\n"
              f"size {len(payload)}\n".encode("ascii"))


class LfsPayloadReviewTests(unittest.TestCase):
    def test_cross_api_ctime_difference_and_same_api_change(self):
        with tempfile.TemporaryDirectory() as td:
            file = Path(td).resolve() / "asset"
            payload = b"stable"
            file.write_bytes(payload)
            import os
            from types import SimpleNamespace
            real_fstat = os.fstat

            def altered(fd, *, changed=False):
                actual = real_fstat(fd)
                values = {name: getattr(actual, name) for name in
                          ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")}
                values["st_ctime_ns"] += 1 + int(changed)
                return SimpleNamespace(**values)

            with patch("examples.lfs_payload_review.os.fstat", side_effect=altered):
                self.assertEqual(read_stable(file), (len(payload), payload,
                                                    hashlib.sha256(payload).hexdigest()))
            calls = 0

            def changing(fd):
                nonlocal calls
                calls += 1
                return altered(fd, changed=calls > 1)

            with patch("examples.lfs_payload_review.os.fstat", side_effect=changing):
                with self.assertRaisesRegex(ReceiptError, "changed during review"):
                    read_stable(file)

            def wrong_size(fd):
                info = altered(fd)
                info.st_size += 1
                return info

            with patch("examples.lfs_payload_review.os.fstat", side_effect=wrong_size):
                with self.assertRaisesRegex(ReceiptError, "changed before read"):
                    read_stable(file)

    def test_match_wrong_bytes_wrong_size_pointer_and_missing(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td).resolve()
            pointer = root / "approved.ptr"
            raw = bytes(range(256)) * 16
            expected = pointer_for(raw)
            pointer.write_bytes(expected)
            for mode, payload in (
                ("match", raw),
                ("digest_mismatch", bytes([1]) + raw[1:]),
                ("size_mismatch", raw[:-1]),
                ("unhydrated_pointer", expected),
                ("different_pointer", pointer_for(b"wrong")),
            ):
                with self.subTest(mode=mode):
                    path = root / mode
                    path.write_bytes(payload)
                    result = review(pointer, path)
                    self.assertEqual(result["status"], mode)
                    self.assertEqual(result["expected_bytes"], len(raw))
                    self.assertEqual(result["observed_bytes"], len(payload))
                    self.assertEqual(path.read_bytes(), payload)
            self.assertEqual(review(pointer, root / "missing")["status"], "missing")
            self.assertEqual(pointer.read_bytes(), expected)

    def test_small_and_empty_payload_and_pointer_shaped_payload(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td).resolve()
            pointer, file = root / "approved.ptr", root / "file"
            for payload in (b"", b"tiny", pointer_for(b"legitimate text fixture")):
                pointer.write_bytes(pointer_for(payload))
                file.write_bytes(payload)
                self.assertEqual(review(pointer, file)["status"], "match")

    def test_unsupported_pointer_and_nonregular_file(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td).resolve()
            pointer, file = root / "approved.ptr", root / "file"
            file.write_bytes(b"test")
            valid = pointer_for(b"test")
            for data in (valid[:-1], valid.replace(b"\n", b"\r\n"), valid + b"extra\n",
                         valid.replace(b"size 4", b"size 04"),
                         valid.replace(b"size 4", b"size 9223372036854775808"),
                         b"x" * 1025):
                pointer.write_bytes(data)
                with self.assertRaises(ReceiptError):
                    review(pointer, file)
            pointer.write_bytes(valid)
            with self.assertRaises(ReceiptError):
                review(pointer, root)

    @unittest.skipUnless(shutil.which("git-lfs"), "requires actual Git LFS")
    def test_real_lfs_pointer_and_actual_cli(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td).resolve()
            raw = root / "asset.bin"
            raw.write_bytes(bytes(range(256)) * 16)
            pointer = root / "pointer"
            pointer.write_bytes(subprocess.check_output(
                ["git-lfs", "pointer", "--file", str(raw)], cwd=root))
            self.assertEqual(pointer.read_bytes(), pointer_for(raw.read_bytes()))
            for asset, expected in [(raw, 0), (pointer, 1)]:
                r = subprocess.run([sys.executable, "-m", "examples.lfs_payload_review",
                                    str(pointer), str(asset)], cwd=ROOT, capture_output=True)
                self.assertEqual(r.returncode, expected, r.stderr)
