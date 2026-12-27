import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from examples.gltf_resource_manifest_review import direct_resources, review
from examples.gltf_resource_replay import CASES, DOCUMENT, fixtures, replay
from packreceipt.core import scan


def encoded(data):
    return json.dumps(data).encode()


class GLTFResourceReceiptTests(unittest.TestCase):
    def test_actual_folder_receipts_all_five_variants(self):
        result = replay()["cases"]
        self.assertEqual([result[c]["matches"] for c in CASES], [True, False, False, False, False])
        for case, path, status in (
            ("missing_image", "tex blue.png", "missing"),
            ("replaced_image", "tex blue.png", "changed"),
            ("missing_buffer", "mesh data.bin", "missing"),
            ("replaced_buffer", "mesh data.bin", "changed"),
        ):
            self.assertEqual(result[case]["files"][path], status)
            self.assertEqual(result[case]["files"]["model.gltf"], "matched")

    def test_uri_and_json_ambiguity_fail_closed(self):
        for uri in ("../asset.bin", "%2e%2e/a", "/a", "http://example.com/a",
                    "a%2Fb", "a%5Cb", "a%2520b", "a%ZZ", "a%FF", "a?x", "a#x",
                    "a%00b", "a b", "data:other;base64,AA==", "a%3Fb"):
            doc = copy.deepcopy(DOCUMENT)
            doc["buffers"][0]["uri"] = uri
            with self.subTest(uri=uri), self.assertRaises(ValueError):
                direct_resources(encoded(doc), "nested/model.gltf")
        for raw in (b'{"asset":{"version":"2.0"},"buffers":[],"buffers":[]}',
                    encoded({"asset": {"version": "2.0"}, "extensionsUsed": ["x"]}),
                    b'{"asset":{"version":"2.0"},"images":[{"uri":"x.png","bufferView":0}]}',
                    b'{"asset":{"version":"2.0"},"buffers":[{}]}',
                    b'{"asset":{"version":"2.0"},"buffers":NaN}',
                    b'{}', b'x' * (1024 * 1024 + 1)):
            with self.subTest(raw=raw[:40]), self.assertRaises(ValueError):
                direct_resources(raw, "model.gltf")

    def test_embedded_declarations_and_unicode_resource_names(self):
        doc = copy.deepcopy(DOCUMENT)
        doc["buffers"] += [{"uri": "data:application/octet-stream;base64,AA=="}]
        doc["images"] += [{"bufferView": 0}, {"uri": "data:image/png;base64,AA=="},
                          {"uri": "%E5%9B%BE%20a.png"}]
        self.assertEqual(direct_resources(encoded(doc), "nested/model.gltf"),
                         (["nested/mesh data.bin"], ["nested/tex blue.png", "nested/图 a.png"],
                          {"buffer_data_uri": 1, "image_data_uri": 1, "image_buffer_view": 1}))

    def test_cli_pin_document_and_resource_membership(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            raw = fixtures(root)
            a, b = scan(root / "complete"), scan(root / "missing_image")
            before, after = root / "a.json", root / "b.json"
            before.write_text(json.dumps(a), encoding="utf-8")
            after.write_text(json.dumps(b), encoding="utf-8")
            pin = hashlib.sha256(before.read_bytes()).hexdigest()
            command = [sys.executable, "-B", "-m", "examples.gltf_resource_manifest_review",
                       str(root / "complete/model.gltf"), "model.gltf", str(before), str(after),
                       "--approved-manifest-sha256"]
            p = subprocess.run(command + [pin], capture_output=True)
            self.assertEqual(p.returncode, 1)
            self.assertEqual(json.loads(p.stdout), review(raw, "model.gltf", a, b))
            p = subprocess.run(command + ["0" * 64], capture_output=True)
            self.assertEqual(p.returncode, 2)
            self.assertFalse(p.stdout)
            with self.assertRaises(ValueError):
                review(raw + b" ", "model.gltf", a, b)
            incomplete = dict(a, files=[f for f in a["files"] if f["path"] != "tex blue.png"])
            with self.assertRaises(ValueError):
                review(raw, "model.gltf", incomplete, b)
