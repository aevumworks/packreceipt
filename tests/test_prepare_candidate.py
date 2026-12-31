import importlib.util
from pathlib import Path
import sys,tempfile,unittest
from unittest.mock import patch
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'scripts'))
try:import prepare_candidate as c
finally:sys.path.pop(0)
class CandidateTests(unittest.TestCase):
    def test_source_digest_is_order_independent_but_path_sensitive(self):
        a={'a':b'1','b':b'2'}
        self.assertEqual(c.source_digest(a),c.source_digest(dict(reversed(list(a.items())))))
        self.assertNotEqual(c.source_digest(a),c.source_digest({'a':b'1','c':b'2'}))
        self.assertNotEqual(c.source_digest(a),c.source_digest({'a':b'2','b':b'1'}))
    def test_mismatch_before_new_output(self):
        with tempfile.TemporaryDirectory() as d,patch.object(c,'snapshot',return_value={'a':b'1'}):
            p=Path(d)/'new'
            with self.assertRaises(ValueError):c.prepare(p,1700000001,'0'*64)
            self.assertFalse(p.exists())
    def test_existing_output_no_overwrite(self):
        with tempfile.TemporaryDirectory() as d,patch.object(c,'snapshot',return_value={'a':b'1'}):
            p=Path(d);f=p/'keep';f.write_bytes(b'unchanged')
            with self.assertRaises(FileExistsError):c.prepare(p,1700000001)
            self.assertEqual(f.read_bytes(),b'unchanged')
    def test_exact_stage_and_roster(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);c.stage({'nested/a':b'1'},p/'source',1700000100)
            self.assertEqual((p/'source/nested/a').read_bytes(),b'1')
            (p/'dist').mkdir();(p/'wheel').mkdir()
            for name in ('SHA256SUMS.txt',f'packreceipt-{c.VERSION}.pyz',f'packreceipt-{c.VERSION}.zip'):(p/'dist'/name).write_bytes(b'a')
            name=f'packreceipt-{c.VERSION}-py3-none-any.whl';(p/'wheel'/name).write_bytes(b'b')
            self.assertEqual(len(c.artifacts(p)),4)
            (p/'dist'/name).write_bytes(b'b')
            with self.assertRaises(ValueError):c.artifacts(p)
    def test_release_set_requires_all_eight(self):
        r=dict(matched=True,source_version=c.VERSION,checks={k:dict(matched=True) for k in c.EXPECTED_CHECKS})
        c.validate_receipt(r)
        r['checks'].pop('wheel_record')
        with self.assertRaises(ValueError):c.validate_receipt(r)
if __name__=='__main__':unittest.main()
