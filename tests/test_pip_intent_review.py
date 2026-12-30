import copy,json,hashlib,subprocess,sys,tempfile,unittest
from pathlib import Path
from packreceipt.pip_intent_review import compare,review

SHA='a'*64
APP={'demo-app':{'version':'1.0','sha256':SHA,'requested':True,'extras':['fast']}}
ROW={'metadata':{'name':'demo_app','version':'1.0','provides_extra':['FAST']},'download_info':{'url':'file:///fictional/demo_app-1.0-py3-none-any.whl','archive_info':{'hashes':{'sha256':SHA}}},'requested':True,'requested_extras':['FAST']}
REPORT={'version':'1','install':[ROW]}
class IntentReceipt(unittest.TestCase):
    def test_intent_and_identity_independence(self):
        self.assertTrue(compare(APP,REPORT)['matched'])
        data=copy.deepcopy(REPORT);data['install'][0].pop('requested_extras')
        self.assertEqual(compare(APP,data)['requested_extras_changed'],['demo-app'])
        self.assertEqual(compare(APP,data)['identity_changed'],[])
        data['install'][0]['requested']=False
        self.assertEqual(compare(APP,data)['requested_root_changed'],['demo-app'])
        data=copy.deepcopy(REPORT);data['install'][0]['metadata']['provides_extra']=[]
        self.assertEqual(compare(APP,data)['undeclared_requested_extras'],['demo-app'])
        self.assertFalse(compare(APP,data)['matched'])
        data=copy.deepcopy(REPORT);data['install'][0]['download_info']['archive_info']['hashes']['sha256']='b'*64
        self.assertEqual(compare(APP,data)['identity_changed'],['demo-app'])
    def test_unavailable_and_cli(self):
        for change in ({'requested':'true'},{'requested_extras':['FAST','fast']},{'requested':False}):
            data=copy.deepcopy(REPORT);data['install'][0].update(change)
            with self.assertRaises(ValueError):compare(APP,data)
        with tempfile.TemporaryDirectory(prefix='请求 intent ') as td:
            p=Path(td);a=p/'a.json';b=p/'b.json';a.write_text(json.dumps(APP));b.write_text(json.dumps(REPORT))
            pin=hashlib.sha256(a.read_bytes()).hexdigest()
            args=[sys.executable,'-S','-B','-m','packreceipt','pip-intent-review',str(a),str(b),'--require-contract-sha256',pin]
            r=subprocess.run(args,capture_output=True);self.assertEqual(r.returncode,0);self.assertEqual(json.loads(r.stdout),review(a,b,pin));self.assertNotIn('fictional',r.stdout.decode())
            data=copy.deepcopy(REPORT);data['install'][0].pop('requested_extras');b.write_text(json.dumps(data))
            self.assertEqual(subprocess.run(args,capture_output=True).returncode,1)
            self.assertEqual(subprocess.run(args[:-1]+['0'*64],capture_output=True).returncode,2)
if __name__=='__main__':unittest.main()
