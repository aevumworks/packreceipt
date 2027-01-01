import json
import subprocess
import sys
import unittest
from packreceipt.constraint_gate_receipt import review

class ConstraintGateTests(unittest.TestCase):
    def test_all_occurrences(self):
        r=review('3.12.16','!=3.12.16, !=9.9.9','pass')
        self.assertFalse(r['matches'])
        self.assertEqual([x['satisfied'] for x in r['clauses']],[False,True])
    def test_order_and_zeros(self):
        self.assertTrue(review('3.12','>=3.0, <=3.12.0')['all_satisfied'])
        self.assertFalse(review('3.12','>=99.0, >=3.0')['all_satisfied'])
        self.assertFalse(review('3.12','>=3.0, >=99.0')['all_satisfied'])
    def test_scope(self):
        for s in ['~=3.12','==3.*','>=3.0,','>=3.0;true','==3.12rc1']:
            with self.subTest(s=s), self.assertRaises(ValueError):review('3.12',s)
    def test_cli(self):
        p=subprocess.run([sys.executable,'-S','-B','-m','packreceipt.constraint_gate_receipt','--version','3.12.16','--specifiers','>=99.0,>=3.0','--observed','pass'],capture_output=True)
        self.assertEqual(p.returncode,1);self.assertFalse(json.loads(p.stdout)['matches'])
