"""Portable regressions for the generated ridge. Requires NumPy only.

The local fixture models the add-on's 24 affected triangles in one winding.
Unedited anchors are rounded. No original game model or archive is needed.
"""
import unittest

import numpy as np

from verdant_horizon import _taper, patch


def unit(t):
    n = np.cross(t[:,1].astype(float)-t[:,0], t[:,2].astype(float)-t[:,0])
    return n/np.linalg.norm(n,axis=1)[:,None]


def fixture(reverse=False):
    # Numbers are local point labels. Two unused anchors are left out.
    nodes = {
        0:(21022,2617,-24777), 3:(21386,1842,-23978), 4:(21427,2929,-25416),
        5:(21681.191,2785.744,-24384.062), 6:(21814,178,-23342),
        7:(21824,-3366,-26040), 8:(22007.271,1924.931,-23574.732),
        9:(22050.598,3118.962,-24892.506), 10:(22247.762,2914.732,-23865.436),
        11:(22418,-3601,-25398), 12:(22431,178,-22946),
        13:(22554.842,1926.004,-23077.535), 14:(22572.502,3264.073,-24257.979),
        15:(22728.926,2916.393,-23262.916), 16:(22844,-31,-23385),
        17:(22969,-3781,-24737), 18:(23069.877,3265.942,-23625.992),
        19:(23571,-3783,-24160),
    }
    triangles = [(6,3,8),(6,8,12),(12,8,13),(3,0,5),(3,5,8),(8,5,10),
                 (8,10,13),(13,10,15),(0,4,5),(5,4,9),(5,9,10),(10,9,14),
                 (10,14,15),(15,14,18),(4,7,9),(9,7,11),(9,11,14),(14,11,17),
                 (14,17,18),(18,17,19),(16,12,13),(16,13,15),(16,15,18),(16,18,19)]
    labels = np.asarray(triangles)
    if reverse:
        labels = labels[:,::-1]
    v = np.asarray([nodes[i] for i in labels.ravel()],dtype="<f4")
    ids = np.arange(len(v)).reshape(-1,3)
    n = np.repeat(np.rint(127*unit(v[ids])).astype("i1"),3,axis=0)
    return v,n,ids,labels.ravel()


def project(eye,goal,points):
    forward = np.subtract(goal,eye)
    forward /= np.linalg.norm(forward)
    right = np.cross(forward,[0.,1.,0.])
    right /= np.linalg.norm(right)
    up = np.cross(right,forward)
    dp = points-eye
    scale = (216/np.tan(np.deg2rad(25)))/(dp@forward)
    return np.column_stack((384+scale*(dp@right),216-scale*(dp@up)))


class HorizonTests(unittest.TestCase):
    def test_welds_bounds_and_normals(self):
        panels = []
        for reverse in (False,True):
            v,n,ids,labels = fixture(reverse)
            original = v.copy()
            moved,faces,_,_,dot = _taper(v,n,ids)
            self.assertEqual((len(moved),len(faces)),(45,24))
            self.assertGreater(dot,.59)
            np.testing.assert_array_equal(v[:,[0,2]],original[:,[0,2]])
            self.assertTrue(np.all(v[:,1]<=original[:,1]))
            np.testing.assert_array_equal(v[labels==16],original[labels==16])
            np.testing.assert_array_equal(v[labels==19],original[labels==19])
            for label in set(labels):
                self.assertEqual(len(np.unique(v[labels==label],axis=0)),1)
            expected = np.repeat(np.rint(127*unit(v[ids])),3,axis=0)
            np.testing.assert_array_equal(n,expected)
            panels.append(v[ids])
        np.testing.assert_array_equal(panels[0],panels[1][:,::-1])

    def test_slope_meets_existing_ridge(self):
        # End-cap X and visible foreground Y measured against the unedited
        # scenery. The height edit should place the cap behind that ridge.
        poses = [
            ([14623.98,154.53,-6630.15],[14740.77,70.15,-7098.49],491,89),
            ([14561.33,219.63,-8011.49],[14678.12,135.26,-8479.83],510,92),
            ([19660.84,273.72,-10912.81],[19777.62,189.21,-11381.13],393,76),
        ]
        v,n,ids,labels = fixture()
        crest = [np.flatnonzero(labels==i)[0] for i in [4,9,14,18]]
        original = v[crest].copy()
        _taper(v,n,ids)
        for eye,goal,x,y in poses:
            old = project(eye,goal,original)
            new = project(eye,goal,v[crest])
            self.assertAlmostEqual(old[-1,0],x,delta=.6)
            self.assertLess(old[-1,1],y-30)
            self.assertGreater(new[-1,1],y+6)
            self.assertTrue(np.all(new[:,1]>=old[:,1]))
            self.assertLess(np.max(abs(np.diff(new[:,1])/np.diff(new[:,0]))),1.5)

    def test_unwelded_shared_corrupt_and_repeated_edits_fail(self):
        for damage in ("moved","shared","normal","repeat"):
            v,n,ids,labels = fixture()
            if damage=="moved":
                v[np.flatnonzero(labels==18)[0],0] += .004
            elif damage=="shared":
                ids[0,0] = ids[0,1]
            elif damage=="normal":
                n[0] = 0
            else:
                _taper(v,n,ids)
            with self.subTest(damage=damage),self.assertRaises(ValueError):
                _taper(v,n,ids)
        with self.assertRaises(ValueError):
            patch(b"","unknown")


if __name__=="__main__":
    unittest.main()
