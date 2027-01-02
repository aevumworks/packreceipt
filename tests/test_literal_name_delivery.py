import tempfile,unittest,subprocess,sys,json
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
    def test_package_cli(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);a=root/"a";b=root/"b";a.mkdir();b.mkdir()
            (a/"中 文").write_bytes(b"one");(b/"a=b中 文").write_bytes(b"one")
            cmd=[sys.executable,"-S","-B","-m","packreceipt","literal-name-review",str(a),str(b),"--rule","prefix=a=b"]
            good=subprocess.run(cmd,capture_output=True,text=True)
            self.assertEqual(good.returncode,0);self.assertTrue(json.loads(good.stdout)["matches"])
            (b/"a=b中 文").write_bytes(b"two")
            bad=subprocess.run(cmd,capture_output=True,text=True)
            self.assertEqual(bad.returncode,1);self.assertEqual(json.loads(bad.stdout)["content_differs"],["a=b中 文"])
            invalid=subprocess.run(cmd[:-1]+["prefix=x/y"],capture_output=True,text=True)
            self.assertEqual(invalid.returncode,2)
    def test_missing_extra(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);a=p/"a";b=p/"b";a.mkdir();b.mkdir()
            (a/"x").write_bytes(b"one");(b/"x").write_bytes(b"one")
            r=review(a,b,["prefix=a=b"]);self.assertEqual(r["missing"],["a=bx"]);self.assertEqual(r["unexpected"],["x"])
if __name__=="__main__":unittest.main()
