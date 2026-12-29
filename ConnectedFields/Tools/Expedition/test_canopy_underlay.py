"""Check projected surface intersections without a stage archive."""
import unittest
import numpy as np
from canopy_underlay import pairs, separation


class RecessTests(unittest.TestCase):
    def test_enclosed_corner_separated_and_reversed(self):
        bed=np.array([[[0,2,0],[0,4,10],[10,2,0]]],float)
        deck=np.array([[[1,1,1],[1,1,5],[3,1,1]]],float)
        for floor in [deck,deck[:,::-1]]:
            np.testing.assert_allclose(separation(floor,bed),[2.])
            np.testing.assert_allclose(separation(bed,floor),[-1.2])
        self.assertTrue(np.isneginf(separation(deck,bed+[40,0,0])[0]))

    def test_edges_intersect_without_a_vertex_inside(self):
        a=np.array([[[-8.,0,-1],[8,0,-1],[0,0,1]]])
        b=np.array([[[-1.,4,-8],[-1,4,8],[1,4,0]]])
        np.testing.assert_allclose(separation(a,b),[4.])
        i,j=pairs(a,np.concatenate([b,b+[1600,0,0],b+[0,-170,0]]))
        self.assertEqual([i.tolist(),j.tolist()],[[0],[0]])

    def test_cliff_has_no_projectable_area(self):
        a=np.array([[[0.,0,0],[0,0,2],[2,0,0]]])
        b=np.array([[[12.,0,0],[12,0,1],[12,4,2]]])
        self.assertTrue(np.isneginf(separation(a,b)[0]))


if __name__=='__main__':unittest.main()
