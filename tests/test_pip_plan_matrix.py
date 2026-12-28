import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from packreceipt.pip_plan_matrix import review,exit_code


class MatrixTests(unittest.TestCase):
    def test_named_matrix_preserves_known_and_missing(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            approved={"roster":{"example":{"version":"1","sha256":"a"*64}},"cases":["a","b","c"]}
            contract=root/"contract.json";contract.write_text(json.dumps(approved))
            pin=hashlib.sha256(contract.read_bytes()).hexdigest()
            def report(name,version,sha):
                p=root/name
                p.write_text(json.dumps({"version":"1","install":[{"metadata":{"name":"example","version":version},
                  "download_info":{"url":"file:///example-1-py3-none-any.whl","archive_info":{"hashes":{"sha256":sha}}}}]}))
                return p
            a=report("a", "1","a"*64);b=report("b","2","b"*64);c=report("c","1","a"*64)
            r=review(contract,pin,[("a",a),("b",b)])
            self.assertEqual(r["counts"],{"matched":1,"different":1,"unavailable":1})
            self.assertEqual(exit_code(r),1)
            self.assertEqual(exit_code(review(contract,pin,[("a",a)])),2)
            bb=report("b","1","a"*64)
            r=review(contract,pin,[("c",c),("b",bb),("a",a)])
            self.assertEqual(exit_code(r),0)
            self.assertEqual([x["case"] for x in r["cases"]],["a","b","c"])
            for bad in ([("a",a),("b",a)],[("a",a),("a",b)],[("other",a)]):
                with self.assertRaises(ValueError):
                    review(contract,pin,bad)
            with self.assertRaises(ValueError):
                review(contract,"0"*64,[("a",a)])
            a.write_text("not json")
            b=report("b","2","b"*64)
            self.assertEqual(exit_code(review(contract,pin,[("a",a),("b",b)])),1)

    def test_cli_invalid_pin_is_unavailable(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"approved.json"
            p.write_text('{}')
            r=subprocess.run([sys.executable,"-S","-B","-m","packreceipt","pip-plan-matrix-review",str(p),
                              "--require-contract-sha256","0"*64],capture_output=True)
            self.assertEqual(r.returncode,2)
