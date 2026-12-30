import unittest
from examples.gltf_cubic_translation_review import controls

class CubicControls(unittest.TestCase):
    def test_unequal_segment_compensation(self):
        t=[0,1,3];v=[(0,0,0),(0,0,0),(6,-3,3),(6,3,0),(4,2,0),(3,6,-3),(-3,6,3),(2,5,1),(0,0,0)]
        w=list(v);w[2]=(3,-1.5,1.5);w[3]=(3,1.5,0);w[5]=(6,12,-6);w[6]=(-6,12,6)
        self.assertEqual(controls(t,v),controls([0,2,3],w));self.assertNotEqual(controls(t,v),controls([0,2,3],v))
        w[3]=v[3];self.assertNotEqual(controls(t,v),controls([0,2,3],w))
