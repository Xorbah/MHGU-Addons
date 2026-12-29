"""No client or retail data needed. Check the topology of the transition layer."""
import unittest
import numpy as np
from canopy_trails import combine, endpoints, light, local, material, refine, strength, xyz


class TrailTests(unittest.TestCase):
    def setUp(self):
        self.g,self.other=endpoints([dict(areas=[2,6],points=[[0,0,0],[0,120,1200]],halfWidth=490)])

    def test_ends_face_into_the_same_trail(self):
        halfway=np.array([[0,60,600]],float)
        for gate in [self.g,self.other]:
            along,side,h=local(halfway,gate)
            np.testing.assert_allclose([along[0],side[0],h[0]],[600.,0.,0.])
        with self.assertRaises(ValueError):
            list(endpoints([dict(areas=[1,5],points=[[0,0,0],[0,5,0]],halfWidth=100)]))

    def test_disappears_off_lane_and_on_stacked_floors(self):
        p=np.array([[0.,0.,0.],[0.,0.,-3000.],[3000.,0.,0.],[0.,600.,0.],
                    [0.,-600.,0.],[0.,0.,2100.]])
        for night in [False,True]:
            self.assertTrue(np.isfinite(light(p,[self.g],night)).all())
        w=strength(p,self.g)
        self.assertGreater(w[0],.8)
        self.assertFalse(w[1:].any())
        self.assertTrue(np.all((w>=0)&(w<=1)))

    def test_refinement_cannot_bridge_a_gap_or_add_an_overhang(self):
        part=np.array([[[0,0,0],[0,150,750],[950,40,0]]],float)
        # A pair of parallel sheets with no shared vertices.
        both=np.concatenate([part,part+[0,480,0]])
        tris=refine(both,self.g,180.)
        heights=tris[:,:,1]-tris[:,:,2]*.2-tris[:,:,0]*40/950
        np.testing.assert_allclose(np.ptp(heights,axis=1),0.,atol=1.e-6)
        self.assertTrue(np.isin(np.round(heights,4),[0.,480.]).all())
        def normals(t):return np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0])
        self.assertTrue((normals(tris)[:,1]>0).all())
        np.testing.assert_allclose(normals(tris).sum(0),normals(both).sum(0))
        self.assertLessEqual(np.linalg.norm(tris-np.roll(tris,1,axis=1),axis=2).max(),180.001)

    def test_tint_is_continuous_at_native_boundary(self):
        p=np.array([[.001,0.,0.],[-.001,0.,0.]])
        for night in [False,True]:
            f=light(p,[self.g],night)
            np.testing.assert_allclose(f[0],f[1],atol=.0001)
        self.assertLess(np.ptp(strength(p,self.g)),.0001)

    def test_local_detail_cannot_change_the_floor(self):
        p=np.array([[0,0,0],[0,50,100],[100,0,0]],float)
        f=np.array([[0,1,2]])
        for night in [False,True]:
            raw,ids=material(p,[0,211,120],f,6,night)
            self.assertEqual(raw.shape,(3,28))
            np.testing.assert_allclose(xyz(raw),p+[0,2.65,0],atol=.00001)
            self.assertEqual(raw[:,-1].tolist(),[0,211,120])
            self.assertTrue(np.array_equal(f,ids))

    def test_batch_uses_a_fresh_index_base(self):
        raw=np.zeros((30001,28),'u1')
        faces=np.array([[0,2,1]])
        groups=list(combine([(raw,faces)]*2))
        self.assertEqual(len(groups),2)
        self.assertTrue(np.array_equal(groups[1][1],faces))
        with self.assertRaises(ValueError):
            list(combine([(raw,np.array([[0,65535,3]]))]))
