import json
from pathlib import Path
import tempfile
import unittest
import zipfile
from examples.wheel_set_spread_replay import A,B,SHARED,wheel,spread,replay
from packreceipt.wheel_set_spread_review import inspect

class Review(unittest.TestCase):
    def test_native(self):
        expected=json.loads((Path(__file__).resolve().parents[1]/"examples/wheel-set-spread-observed.json").read_text())
        self.assertEqual(replay(),expected)
    def test_projection_boundaries(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            a=wheel(root,A,{"a":b"file"})
            b=wheel(root,B,{spread(B,"a/b"):b"child"})
            result=inspect([a,b])
            self.assertFalse(result["matched"])
            self.assertEqual(result["file_ancestor_conflicts"],[{"file":"a","descendant":"a/b",
                "file_sources":[{"wheel":a.name,"archive_path":"a"}],
                "descendant_sources":[{"wheel":b.name,"archive_path":spread(B,"a/b")}]}])
            self.assertEqual(result,inspect([b,a]))
            with self.assertRaises(ValueError):inspect([a,a])
            with self.assertRaises(ValueError):inspect([])
            with self.assertRaises(ValueError):inspect([root/"absent.whl"])
            # Same path in excluded headers is not a claim for shared library.
            b=wheel(root,B,{spread(B,"a","headers"):b"header"})
            self.assertTrue(inspect([a,b])["matched"])
            raw=root/"bad";raw.mkdir();bad=raw/a.name
            with zipfile.ZipFile(a) as src,zipfile.ZipFile(bad,"w") as dst:
                for n in src.namelist():dst.writestr(n,b"changed" if n=="a" else src.read(n))
            result=inspect([bad,b])
            self.assertFalse(result["matched"]);self.assertFalse(result["coverage_complete"])

    def test_explicit_large_member_budget(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            a=wheel(root,A,{"large":b"x"*(32*1024*1024+1)})
            with self.assertRaises(ValueError):inspect([a])
            self.assertTrue(inspect([a],max_member=64*1024*1024)["matched"])
            with self.assertRaises(ValueError):inspect([a],max_member=129*1024*1024)
            with self.assertRaises(ValueError):inspect([a],max_member=1)
