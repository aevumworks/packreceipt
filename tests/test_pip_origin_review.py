import hashlib,json,subprocess,sys,tempfile,unittest
from pathlib import Path
from packreceipt.pip_origin_review import classify,review

class InstalledOrigin(unittest.TestCase):
 def test_declared_classes_and_no_index_inference(self):
  u='file:///fictional/path';h='a'*64;c='b'*40
  for data,kind in [(None,'unrecorded'),({'url':u,'archive_info':{'hashes':{'sha256':h}}},'local-archive'),({'url':u,'dir_info':{}},'local-directory'),({'url':u,'dir_info':{'editable':True}},'local-editable'),({'url':u,'vcs_info':{'vcs':'git','commit_id':c}},'local-git')]:self.assertEqual(classify(data)['kind'],kind)
  for data in ({'url':'https://example.invalid/a','dir_info':{}},{'url':u,'archive_info':{'hashes':{'sha256':h},'hash':'sha256='+'c'*64}},{'url':u,'dir_info':{'editable':1}}):
   with self.assertRaises(ValueError):classify(data)
 def test_explicit_plan_cli_and_missing_declaration(self):
  with tempfile.TemporaryDirectory() as td:
   root=Path(td);dist=root/'example-1.0.dist-info';dist.mkdir();(dist/'METADATA').write_text('Name: Example\nVersion: 1.0\n\n');origin=dist/'direct_url.json';origin.write_text(json.dumps({'url':'file:///fictional/path','dir_info':{'editable':True}}));plan=root/'approved.json';plan.write_text(json.dumps({'name':'example','version':'1.0','kind':'local-editable','url':'file:///fictional/path'}));pin=hashlib.sha256(plan.read_bytes()).hexdigest()
   r=review(plan,dist,pin);self.assertTrue(r['matched']);self.assertNotIn('fictional',json.dumps(r));args=[sys.executable,'-S','-B','-m','packreceipt','pip-origin-review',str(plan),str(dist),'--require-contract-sha256',pin];self.assertEqual(subprocess.run(args,capture_output=True).returncode,0)
   origin.unlink();r=review(plan,dist,pin);self.assertEqual(r['observed_kind'],'unrecorded');self.assertFalse(r['matched']);self.assertEqual(subprocess.run(args,capture_output=True).returncode,1)
   origin.write_text('null');self.assertEqual(subprocess.run(args,capture_output=True).returncode,2);self.assertEqual(subprocess.run(args[:-1]+['0'*64],capture_output=True).returncode,2)
if __name__=='__main__':unittest.main()
