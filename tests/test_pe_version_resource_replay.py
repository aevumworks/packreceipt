import hashlib
import json
from pathlib import Path
import unittest
ROOT=Path(__file__).resolve().parents[1]
class PEVersionCaptureTests(unittest.TestCase):
    def test_fixed_version_policy(self):
        from examples.pe_version_review import _version_tuple
        self.assertEqual(_version_tuple("0.0.0.0"),[0,0,0,0])
        self.assertEqual(_version_tuple("3.12.10150.1013"),[3,12,10150,1013])
        for bad in ("3.12.10","3.12.10.-1","3.12.10.65536","3.12.10.０",[0,0,0,True]):
            with self.assertRaises(ValueError):_version_tuple(bad)

    def test_native_capture(self):
        raw=(ROOT/"examples/pe-version-resource-observed.json").read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(),"cb440a0db79281869e5c8b44424553ca227c9cfade2bb1a69fd279614b630e36")
        d=json.loads(raw)
        self.assertEqual((d["artifacts"],d["executables"],d["executed_binaries"]),(3,8,0))
        self.assertEqual(len(d["rows"]),8)
        uv=[r for r in d["rows"] if r["artifact"].startswith("uv-")]
        py=[r for r in d["rows"] if r["artifact"].startswith("python-")]
        self.assertEqual(len(uv),6);self.assertEqual(len(py),2)
        for r in uv:
            self.assertFalse(r["objdump_version_type_present"])
            self.assertFalse(r["version_resource_present"])
            self.assertEqual(r["status"],"different")
            self.assertEqual(r["fixed_versions"],[])
        for r in py:
            self.assertTrue(r["objdump_version_type_present"])
            self.assertTrue(r["version_resource_present"])
            self.assertEqual(r["status"],"match")
            self.assertEqual(r["fixed_versions"][0]["file"],[3,12,10150,1013])
            self.assertEqual(r["strings"],[{"FileVersion":"3.12.10","ProductName":"Python","ProductVersion":"3.12.10"}])
if __name__=="__main__":unittest.main()
