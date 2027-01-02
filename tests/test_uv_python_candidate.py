import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import unittest
from packreceipt.uv_python_candidate import candidate,review_path,exit_code

ROOT=Path(__file__).resolve().parents[1]
EX=ROOT/'examples/uv-python-candidate'

class CandidateTests(unittest.TestCase):
    def setUp(self):
        self.policy=json.loads((EX/'policy.json').read_bytes())
        self.old=json.loads((EX/'catalog-01315.json').read_bytes())
        self.new=json.loads((EX/'catalog-0140.json').read_bytes())

    def test_version_key_same_build_different(self):
        a,b=[candidate(r,self.policy)['selected'] for r in (self.old,self.new)]
        self.assertEqual(a['key'],b['key'])
        self.assertNotEqual(a['url'],b['url'])
        for file,expected in [('catalog-01315.json',0),('catalog-0140.json',1)]:
            p=EX/file;pin=hashlib.sha256(p.read_bytes()).hexdigest()
            before=p.read_bytes()
            result=review_path(p,EX/'policy.json',pin,a['key'],a['url'])
            self.assertEqual(exit_code(result),expected)
            cli=subprocess.run([sys.executable,'-S','-B','-m','packreceipt','uv-python-candidate',str(p),str(EX/'policy.json'),'--require-catalog-sha256',pin,'--expect-key',a['key'],'--expect-url',a['url']],cwd=ROOT,capture_output=True,text=True)
            self.assertEqual(cli.returncode,expected)
            self.assertEqual(json.loads(cli.stdout),result)
            self.assertEqual(p.read_bytes(),before)

    def test_stable_order_and_no_match(self):
        pre=copy.deepcopy(self.old[0]);pre['version']='3.12.17rc1';pre['version_parts']['patch']=17
        pre['key']=pre['key'].replace('3.12.16','3.12.17rc1')
        x=candidate([pre,*self.old],self.policy)
        self.assertEqual(x['selected']['version'],'3.12.16');self.assertEqual(x['excluded_prerelease'],1)
        self.assertIsNone(candidate([pre],self.policy)['selected'])
        self.assertEqual(candidate(list(reversed(self.old)),self.policy)['selected'],x['selected'])

    def test_invalid(self):
        with self.assertRaises(ValueError):candidate(self.old+[self.old[0]],self.policy)
        x=copy.deepcopy(self.old);x[0]['key']='wrong'
        with self.assertRaises(ValueError):candidate(x,self.policy)
        x=copy.deepcopy(self.old);x[0]['version_parts']['major']=True
        with self.assertRaises(ValueError):candidate(x,self.policy)
        with self.assertRaises(ValueError):review_path(EX/'catalog-01315.json',EX/'policy.json','0'*64)
