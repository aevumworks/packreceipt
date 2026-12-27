import copy
import hashlib
import io
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

from examples.gltf_resource_manifest_review import (
    MAX_GLB, read_glb, review_glb, direct_resources,
)
from examples.gltf_resource_replay import DOCUMENT, GLB_CASES, glb_fixtures, glb_bytes, replay
from packreceipt.core import scan


class GLBResourceReceiptTests(unittest.TestCase):
    def test_native_folder_variants(self):
        rows = replay(binary=True)["cases"]
        self.assertEqual([rows[c]["matches"] for c in GLB_CASES], [True, False, False, False])
        self.assertEqual(rows["missing_image"]["files"]["tex blue.png"], "missing")
        self.assertEqual(rows["replaced_image"]["files"]["tex blue.png"], "changed")
        self.assertEqual(rows["replaced_bin"]["files"]["model.glb"], "changed")
        for row in rows.values():
            self.assertEqual(row["bin_chunk_bytes"], 60)
            self.assertEqual(row["embedded_declarations"]["glb_bin_buffer"], 1)

    def test_streamed_hash_binds_full_binary_not_just_json(self):
        document = copy.deepcopy(DOCUMENT)
        del document["buffers"][0]["uri"]
        document["buffers"][0]["byteLength"] = 2 * 1024 * 1024 + 1
        blob = glb_bytes(document, b"x" * document["buffers"][0]["byteLength"])

        class BoundedRead(io.BytesIO):
            def read(self, n=-1):
                if not 0 <= n <= 1024 * 1024:
                    raise AssertionError("unbounded read")
                return super().read(n)

        raw, bin_length, size, digest = read_glb(BoundedRead(blob))
        self.assertEqual(size, len(blob))
        self.assertEqual(digest, hashlib.sha256(blob).hexdigest())
        self.assertEqual(bin_length, 2 * 1024 * 1024 + 4)
        self.assertEqual(direct_resources(raw, "model.glb", bin_length=bin_length)[2]["glb_bin_buffer"], 1)
        changed = bytearray(blob)
        changed[-16] ^= 1
        actual = read_glb(BoundedRead(changed))
        self.assertEqual(actual[:3], (raw, bin_length, size))
        self.assertNotEqual(actual[3], digest)

    def test_bad_container_and_bin_declaration_refused(self):
        doc = copy.deepcopy(DOCUMENT)
        del doc["buffers"][0]["uri"]
        blob = glb_bytes(doc, b"x"*60)
        wrong_size = bytearray(blob)
        struct.pack_into("<I", wrong_size, 8, MAX_GLB + 4)
        unknown = bytearray(blob)
        unknown[-64:-60] = b"TEST"
        for data in (b"glTF", blob[:-1], blob + b"x", bytes(wrong_size),
                     bytes(unknown), b"BAD!" + blob[4:], blob[:4] + b"\x01\0\0\0" + blob[8:]):
            with self.subTest(size=len(data)), self.assertRaises(ValueError):
                read_glb(io.BytesIO(data))
        for document, payload in ((doc, b"x"*64), (doc, b"x"*56), (doc, None),
                                  (DOCUMENT, b"x"*60)):
            raw, bin_length, _, _ = read_glb(io.BytesIO(glb_bytes(document, payload)))
            with self.assertRaises(ValueError):
                direct_resources(raw, "model.glb", bin_length=bin_length)

    def test_cli_explicit_glb_and_approval(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            glb_fixtures(root)
            a, b = scan(root / "complete"), scan(root / "replaced_bin")
            before, after = root / "a.json", root / "b.json"
            before.write_text(json.dumps(a), encoding="utf-8")
            after.write_text(json.dumps(b), encoding="utf-8")
            pin = hashlib.sha256(before.read_bytes()).hexdigest()
            model = root / "complete/model.glb"
            args = [sys.executable, "-B", "-m", "examples.gltf_resource_manifest_review",
                    str(model), "model.glb", str(before), str(after), "--approved-manifest-sha256", pin]
            self.assertEqual(subprocess.run(args, capture_output=True).returncode, 2)
            proc = subprocess.run(args + ["--glb"], capture_output=True)
            self.assertEqual(proc.returncode, 1)
            with model.open("rb") as stream:
                self.assertEqual(json.loads(proc.stdout), review_glb(stream, "model.glb", a, b))
            with (root / "replaced_bin/model.glb").open("rb") as stream:
                with self.assertRaises(ValueError):
                    review_glb(stream, "model.glb", a, b)
