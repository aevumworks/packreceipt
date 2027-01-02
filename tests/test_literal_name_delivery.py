import tempfile,unittest
from pathlib import Path
from examples.literal_name_delivery import transform,review
class NameDelivery(unittest.TestCase):
    def test_literal(self):
        self.assertEqual(transform("中 文=a.txt",["prefix=a=b","suffix==v2"]),"a=b中 文=a.txt=v2")
    def test_invalid(self):
        for r in ["command=x","prefix=a/b","prefix","suffix=x\\y"]:
            with self.assertRaises(ValueError):transform("file",[r])
    def test_compare(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);a=p/"a";b=p/"b";a.mkdir();b.mkdir()
            (a/"x=y").write_bytes(b"one");(b/"a=b x=y").write_bytes(b"one")
            self.assertTrue(review(a,b,["prefix=a=b "])["matches"])
            (b/"a=b x=y").write_bytes(b"two")
            self.assertEqual(review(a,b,["prefix=a=b "])["content_differs"],["a=b x=y"])
    def test_missing_extra(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);a=p/"a";b=p/"b";a.mkdir();b.mkdir()
            (a/"x").write_bytes(b"one");(b/"x").write_bytes(b"one")
            r=review(a,b,["prefix=a=b"]);self.assertEqual(r["missing"],["a=bx"]);self.assertEqual(r["unexpected"],["x"])
if __name__=="__main__":unittest.main()
