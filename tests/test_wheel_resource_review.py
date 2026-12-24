import importlib.util
import hashlib
from pathlib import Path
import tempfile
import unittest
import zipfile

SPEC = importlib.util.spec_from_file_location("wheel_resource_review",
    Path(__file__).resolve().parents[1] / "examples" / "wheel_resource_review.py")
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class WheelResourceTests(unittest.TestCase):
    def test_missing_and_hash_mismatch(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "fixture.whl"
            with zipfile.ZipFile(path, "w") as z:
                z.writestr("demo/data/schema.json", b"42")
                z.writestr("demo/empty.txt", b"")
            complete = MODULE.review(path, {"demo/data/schema.json": hashlib.sha256(b"42").hexdigest()})
            self.assertTrue(complete["matched"])
            before = path.read_bytes()
            incomplete = MODULE.review(path, {"demo/data/schema.json": "0"*64,
                "demo/other.json": None, "demo/empty.txt": None})
            self.assertEqual(incomplete["resources"], {
                "demo/data/schema.json": "hash_mismatch", "demo/other.json": "missing",
                "demo/empty.txt": "empty"})
            self.assertFalse(incomplete["matched"])
            self.assertEqual(path.read_bytes(), before)

    def test_invalid_contracts(self):
        for contract in ({}, {"../schema.json": None}, {"a//b": None}, {"a": "bad"}):
            with self.assertRaises(ValueError):
                MODULE.validate(contract)
        with self.assertRaises(ValueError):
            MODULE.unique_object([("a", None), ("a", None)])


if __name__ == "__main__":
    unittest.main()
