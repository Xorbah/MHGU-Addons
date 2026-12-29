"""Portable checks for the Area 6 banks and the overlaid plant material."""
import unittest
import numpy as np

import verdant_edges as edge
from fern_paths import xyz,texcoord


def plane(xz,faces,y,limit):
    return np.full(len(xz),-80.)


EMPTY=np.empty((0,3,3))


class Banks(unittest.TestCase):
    def test_deck_boundary_and_fold(self):
        for rail,spur,complement in [(edge.SPUR,True,6),(edge.EAST,False,0)]:
            p,faces,t,d,top=edge.geometry(np.array(rail),spur,EMPTY,EMPTY,plane)
            strips=p[:6*len(top)].reshape(-1,6,3)
            np.testing.assert_allclose(strips[:,0],top)
            np.testing.assert_allclose(strips[:21,:,[0,2]],
                np.repeat(top[:21,None,[0,2]],6,axis=1))
            self.assertTrue((strips[:,-1,1]<-90).all())
            self.assertEqual(len(faces),10*(len(top)-1)+complement)
            self.assertEqual(set(np.unique(faces)),set(range(len(p))))
            for night in (False,True):
                raw,ids=edge.roll_cover(p,faces,top,t,d,night)
                self.assertEqual(len(ids),len(faces)-complement)
                self.assertTrue(np.isfinite(texcoord(raw)).all())
                self.assertGreater(np.linalg.norm(texcoord(raw)[0]-texcoord(raw)[5]),.03)
                a,b,c=xyz(raw)[ids].transpose(1,0,2)
                self.assertTrue((np.cross(b-a,c-a)[:,1]>.01).all())

    def test_uncovered_segment(self):
        def gap(xz,faces,y,limit):
            out=plane(xz,faces,y,limit)
            if len(y)>80:
                out[len(y)//2]=-np.inf
            return out
        with self.assertRaisesRegex(ValueError,'Floating bank toe'):
            edge.geometry(np.array(edge.SPUR),True,EMPTY,EMPTY,gap)

    def test_unbound_corner(self):
        with self.assertRaisesRegex(ValueError,'Missing shoulder'):
            edge.geometry(np.array(edge.EAST),False,EMPTY,EMPTY,
                          lambda x,f,y,l:np.full(len(x),-np.inf))

    def test_ambiguous_or_wrong_winding(self):
        a,b,c=np.array(edge.EAST[:3])
        np.testing.assert_array_equal(edge._edges(np.array([[a,b,c]]),[a,b]),[a,b])
        for faces in ([[a,b,c],[a,b,c]],[[b,a,c]]):
            with self.assertRaisesRegex(ValueError,'shelf edge'):
                edge._edges(np.array(faces),[a,b])


if __name__=='__main__':unittest.main()
