import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from examples import public_box_resource_replay as box
from examples.gltf_resource_replay import glb_bytes


class PublicBoxReplayContractTests(unittest.TestCase):
    def test_pinned_source_is_required_before_any_replay(self):
        # Original tiny test data, no third-party model distribution or network.
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            payloads = {
                "glTF/BoxTextured.gltf": b'{"asset":{"version":"2.0"},"buffers":[{"uri":"BoxTextured0.bin"}],"images":[{"uri":"CesiumLogoFlat.png"}]}',
                "glTF/BoxTextured0.bin": b"original fictional buffer",
                "glTF/CesiumLogoFlat.png": b"fictional texture bytes",
                "glTF-Binary/BoxTextured.glb": glb_bytes({"asset":{"version":"2.0"}}),
            }
            pins = {name: (len(data), hashlib.sha256(data).hexdigest()) for name, data in payloads.items()}
            for name, data in payloads.items():
                target = root / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
            with patch.object(box, "FILES", pins):
                result = box.replay(root)
                self.assertTrue(result["sources_unchanged"])
                self.assertEqual([result["cases"][case]["matches"] for case in (
                    "complete", "missing_image", "changed_image", "missing_buffer", "changed_buffer"
                )], [True, False, False, False, False])
                self.assertTrue(result["fully_embedded_glb"]["whole_file_matches"])
                (root / "glTF/BoxTextured0.bin").write_bytes(b"x" * len(payloads["glTF/BoxTextured0.bin"]))
                with self.assertRaises(ValueError):
                    box.replay(root)
