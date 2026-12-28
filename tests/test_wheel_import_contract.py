import base64,csv,hashlib,io,json,tempfile,unittest,zipfile
from pathlib import Path
from packreceipt.import_origin_review import compile_contract,review

def create(root,extra=None,bad_record=False):
    wheel=root/"sample-1.0-py3-none-any.whl";info="sample-1.0.dist-info"
    files={"sample.py":b"raise RuntimeError('no importing')\n",info+"/METADATA":b"Metadata-Version: 2.1\nName: sample\nVersion: 1.0\n",info+"/WHEEL":b"Wheel-Version: 1.0\nRoot-Is-Purelib: true\nTag: py3-none-any\n"}
    files.update(extra or {})
    rec=io.StringIO(newline="");writer=csv.writer(rec,lineterminator="\n")
    for n,b in files.items():writer.writerow((n,"sha256="+base64.urlsafe_b64encode(hashlib.sha256(b).digest()).decode().rstrip("="),len(b)+(1 if bad_record and n=="sample.py" else 0)))
    writer.writerow((info+"/RECORD","",""));files[info+"/RECORD"]=rec.getvalue().encode()
    with zipfile.ZipFile(wheel,"w") as z:
        for n,b in files.items():z.writestr(n,b)
    return wheel,hashlib.sha256(wheel.read_bytes()).hexdigest(),files["sample.py"]

class CompileImportContractTests(unittest.TestCase):
    def test_pinned_compilation_review_and_exclusive_output(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t).resolve();wheel,pin,data=create(root);out=root/"c.json";target=root/"install";target.mkdir()
            (target/"sample.py").write_bytes(data)
            with self.assertRaises(ValueError):compile_contract(wheel,"0"*64,"sample",0,out)
            self.assertFalse(out.exists())
            r=compile_contract(wheel,pin,"sample",0,out)
            self.assertTrue(review(out,r["contract_sha256"],[target])["matched"])
            b=out.read_bytes();self.assertEqual(json.loads(b)["approved_wheel_sha256"],pin)
            with self.assertRaises(FileExistsError):compile_contract(wheel,pin,"sample",0,out)
            self.assertEqual(out.read_bytes(),b)
    def test_reject_ambiguous_remapped_invalid_record_and_missing(self):
        for extra,bad,mod in [({"sample/__init__.py":b"x"},False,"sample"),({"sample-1.0.data/purelib/other.py":b"x"},False,"sample"),({},True,"sample"),({},False,"missing")]:
            with self.subTest(extra=extra,bad=bad,mod=mod),tempfile.TemporaryDirectory() as t:
                root=Path(t).resolve();wheel,pin,_=create(root,extra,bad);out=root/"contract.json"
                with self.assertRaises(ValueError):compile_contract(wheel,pin,mod,0,out)
                self.assertFalse(out.exists())
