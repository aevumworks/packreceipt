import unittest
from packreceipt.version_gate_receipt import expected,review
class TestGate(unittest.TestCase):
    def test_zero_tail(self):
        for v in ('1','1.0','1.0.0'):
            self.assertEqual(expected('1.0.0',v),dict(eq=True,ne=False,lt=False,le=True,gt=False,ge=True))
        self.assertTrue(expected('1.2','1.10')['lt'])
    def test_trailing_zero_vector(self):
        self.assertTrue(expected('0','0.0.0')['eq'])
        self.assertTrue(expected('1.0.1','1')['gt'])
        self.assertTrue(expected('1.1','1.1.0.1')['lt'])
    def test_boolean_contradiction(self):
        p=[dict(id='check',left='2.1',right='2.1.0',representation='tuple')]
        a=[dict(id='check',**expected('2.1','2.1.0'))]
        self.assertTrue(review(p,a)['matched'])
        a[0]['ne']=True;r=review(p,a);self.assertEqual(r['contradictions'],1);self.assertEqual(r['rows'][0]['different'],['ne'])
        a[0]['ne']=1
        with self.assertRaises(ValueError):review(p,a)
    def test_scope(self):
        for v in ('1.0rc1','1.0+cpu','01.0','','1.-2'):
            with self.assertRaises(ValueError):expected(v,'1')
if __name__=='__main__':unittest.main()
