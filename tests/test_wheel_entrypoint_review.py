import configparser
import unittest
from scripts.wheel_entrypoint_review import parse,validate,unique

class WheelEntrypointTests(unittest.TestCase):
    def test_exact_targets_and_unsupported_declarations(self):
        self.assertEqual(parse(b"[console_scripts]\nrun = fixture:main\n"),{"run":"fixture:main"})
        self.assertEqual(parse(b"[gui_scripts]\nrun = fixture:main\n"),{})
        for data in (b"[console_scripts]\nrun=x:y\nrun=z:w\n",
                     b"[console_scripts]\nRun=x:y\nrun=x:y\n",
                     b"[DEFAULT]\nrun=x:y\n[console_scripts]\n",
                     b"[console_scripts]\nrun = fixture:main [extra]\n",
                     b"[console_scripts]\n../run = fixture:main\n"):
            with self.assertRaises((ValueError,configparser.Error)):parse(data)
        with self.assertRaises(ValueError):unique([("run","x:y"),("run","x:z")])
        with self.assertRaises(ValueError):validate({"run":"module"})

    def test_integrity_failure_and_missing_extra_inventory(self):
        import base64,csv,hashlib,io,zipfile,tempfile
        from pathlib import Path
        from scripts.wheel_entrypoint_review import review
        prefix="demo-0.1.dist-info/"
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/"demo.whl"
            for valid,metadata,wanted in ((True,b"[console_scripts]\nother=x:y\n",{"run":"missing","other":"unexpected"}),
                                          (False,b"[console_scripts]\nrun=x:y\n",None)):
                member=prefix+"entry_points.txt"; record=prefix+"RECORD"
                digest="sha256="+base64.urlsafe_b64encode(hashlib.sha256(metadata).digest()).decode().rstrip("=")
                out=io.StringIO(newline="")
                csv.writer(out).writerows([[member,digest if valid else "sha256=bad",str(len(metadata))],[record,"",""]])
                with zipfile.ZipFile(path,"w") as archive:
                    archive.writestr(member,metadata);archive.writestr(record,out.getvalue())
                before=path.read_bytes()
                r=review(path,{"run":"x:y"})
                self.assertEqual(r,{"matched":False,"record_matches":valid,"entries":wanted})
                self.assertEqual(path.read_bytes(),before)
