import copy,json,hashlib,subprocess,sys,tempfile,unittest
from pathlib import Path
from packreceipt.pip_intent_review import compare,review,compile_intent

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
    def test_compile_separate_roots_and_constraints(self):
        data=copy.deepcopy(APP)
        data['demo-dep']={'version':'2.1','sha256':'b'*64,'requested':False,'extras':[]}
        with tempfile.TemporaryDirectory() as td:
            p=Path(td);c=p/'contract.json';c.write_text(json.dumps(data));pin=hashlib.sha256(c.read_bytes()).hexdigest()
            out=p/'compiled';result=compile_intent(c,out,pin)
            self.assertEqual((out/'roots.txt').read_text(),f'demo-app[fast]==1.0 --hash=sha256:{SHA}\n')
            self.assertEqual((out/'constraints.txt').read_text(),'demo-dep==2.1 --hash=sha256:'+'b'*64+'\n')
            self.assertEqual(result['root_count'],1);self.assertEqual(result['constraint_count'],1)
            with self.assertRaises(FileExistsError):compile_intent(c,out,pin)
            with self.assertRaises(ValueError):compile_intent(c,p/'bad','0'*64)
            self.assertFalse((p/'bad').exists())
            data['demo-app']['requested']=False;data['demo-app']['extras']=[]
            c.write_text(json.dumps(data));pin=hashlib.sha256(c.read_bytes()).hexdigest()
            with self.assertRaises(ValueError):compile_intent(c,p/'no-roots',pin)
            self.assertFalse((p/'no-roots').exists())
if __name__=='__main__':unittest.main()
