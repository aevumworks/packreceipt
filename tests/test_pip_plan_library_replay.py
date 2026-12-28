import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from examples.pip_plan_library_replay import replay,report
from examples.wheel_set_spread_replay import A,wheel
from packreceipt.pip_plan_review import review
from packreceipt.wheel_set_spread_review import inspect

class LibraryPlan(unittest.TestCase):
    def test_native(self):
        expected=json.loads((Path(__file__).resolve().parents[1]/"examples/pip-plan-library-observed.json").read_text())
        self.assertEqual(replay(),expected)
    def test_required_approval_and_second_hash(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp);house=root/"house";house.mkdir()
            w=wheel(house,A,{"a":b"first"});sha=hashlib.sha256(w.read_bytes()).hexdigest()
            approved=root/"approved.json";approved.write_text(json.dumps({A.replace("_","-"):{"version":"1.0","sha256":sha}}))
            pin=hashlib.sha256(approved.read_bytes()).hexdigest();plan=root/"plan.json";report([w],plan)
            self.assertTrue(review(approved,plan,pin,house,require_coinstalled_libs=True)["matched"])
            for invalid_pin in (None,"0"*64):
                with self.assertRaises(ValueError):review(approved,plan,invalid_pin,house,require_coinstalled_libs=True)
            with self.assertRaises(ValueError):review(approved,plan,pin,require_coinstalled_libs=True)
            with self.assertRaises(ValueError):review(approved,plan,pin,house,max_member_mib=64)
            def substitute(paths,**kw):
                wheel(house,A,{"a":b"second"})
                return inspect(paths,**kw)
            # Simulate a changed byte snapshot between otherwise successful
            # wheelhouse matching and structural projection.
            with patch("packreceipt.wheel_set_spread_review.inspect",side_effect=substitute):
                with self.assertRaises(ValueError):review(approved,plan,pin,house,require_coinstalled_libs=True)
