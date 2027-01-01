import hashlib,json,os,subprocess,sys
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from packreceipt.core import scan
from packreceipt.zipapp_stage import publish,archive_roster,roster
from packreceipt.zipapp_name_receipt import review

class StageTest(unittest.TestCase):
    def make(self,root,name,value):
        p=root/name;p.mkdir()
        (p/"__main__.py").write_bytes(f"# {value}\n".encode())
        (p/"lib").mkdir();(p/"lib"/"data.txt").write_text(str(value))
        return p,scan(p)
    def test_versioned_real_archives(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp);out=root/"out";out.mkdir()
            plans=[]
            for n,name in enumerate(["app","app.v1","app.v2","app.v1.debug","tool.one","tool.two","plain name","版本.v1","版本.v2",".hidden","a.b.c","a.b.d"]):
                src,manifest=self.make(root,name,n)
                r=publish(src,out,manifest)
                self.assertEqual(r["target"],name+".pyz")
                dest=out/r["target"]
                self.assertEqual(archive_roster(dest,roster(manifest)),roster(manifest))
                plans.append({"name":name,"main_sha256":hashlib.sha256((src/"__main__.py").read_bytes()).hexdigest()})
                with self.assertRaises(FileExistsError):publish(src,out,manifest)
                self.assertEqual(roster(scan(src)),roster(manifest))
            self.assertTrue(review(plans,out)["matched"])
            self.assertEqual(len(list(out.iterdir())),12)
    def test_wrong_payload_and_competing_writer(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp);out=root/"out";out.mkdir()
            src,manifest=self.make(root,"app.v1",1)
            (src/"lib"/"data.txt").write_bytes(b"wrong")
            with self.assertRaises(ValueError):publish(src,out,manifest)
            self.assertFalse(list(out.iterdir()))
            (src/"lib"/"data.txt").write_text("1")
            (src/"extra").write_text("unexpected")
            with self.assertRaises(ValueError):publish(src,out,manifest)
            (src/"extra").unlink()
            link=os.link
            def compete(a,b):
                Path(b).write_bytes(b"winner")
                return link(a,b)
            with patch("packreceipt.zipapp_stage.os.link",side_effect=compete):
                with self.assertRaises(FileExistsError):publish(src,out,manifest)
            self.assertEqual((out/"app.v1.pyz").read_bytes(),b"winner")
            self.assertEqual(len(list(out.iterdir())),1)
    def test_cli_pin(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp);out=root/"out";out.mkdir()
            src,manifest=self.make(root,"app.v2",2);plan=root/"approved.json"
            plan.write_text(json.dumps(manifest))
            cmd=[sys.executable,"-S","-B","-m","packreceipt.zipapp_stage",str(src),str(out),str(plan),"--require-manifest-sha256"]
            self.assertEqual(subprocess.run(cmd+["0"*64],capture_output=True).returncode,2)
            self.assertEqual(subprocess.run(cmd+[hashlib.sha256(plan.read_bytes()).hexdigest()],capture_output=True).returncode,0)
            self.assertEqual(len(list(out.iterdir())),1)
    def test_destination_inside_source(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp);src,manifest=self.make(root,"app.v3",3)
            (src/"nested").mkdir()
            with self.assertRaises(ValueError):publish(src,src/"nested"/"..",manifest)
