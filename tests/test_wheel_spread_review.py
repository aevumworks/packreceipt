import json
from pathlib import Path
import tempfile
import unittest
from examples.wheel_spread_replay import wheel,DIST,DATA,F,replay
from packreceipt.wheel_review import inspect,ReviewUnavailable

class Review(unittest.TestCase):
    def test_projection_edges(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/(DIST+"-py3-none-any.whl")
            wheel(p,{"a":b"a",DATA+"purelib/a/child":b"b",DATA+"scripts/a":b"s"})
            result=inspect(p,require_coinstalled_libs=True)
            check=result["checks"]["coinstalled_library_paths"]
            self.assertFalse(result["matched"])
            self.assertEqual(check["file_ancestor_conflicts"],[{"file":"a","descendant":"a/child"}])
            self.assertEqual(check["excluded_nonlibrary_files"],1)
            wheel(p,{"a":b"a",DATA+"headers/a":b"b",DATA+"data/a":b"c"})
            self.assertTrue(inspect(p,require_coinstalled_libs=True)["matched"])
            wheel(p,{DATA+"unknown/a":b"a"})
            with self.assertRaises(ReviewUnavailable):inspect(p,require_coinstalled_libs=True)
            wheel(p,{"other-1.0.data/purelib/a":b"a"})
            with self.assertRaises(ReviewUnavailable):inspect(p,require_coinstalled_libs=True)
    def test_native_offline(self):
        expected=json.loads((Path(__file__).resolve().parents[1]/"examples/wheel-spread-observed.json").read_text())
        self.assertEqual(replay(),expected)
