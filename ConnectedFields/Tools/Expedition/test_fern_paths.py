"""Procedural trail art tests. No game client or stage archive needed."""
import unittest

import numpy as np

from fern_paths import clusters, deck_details, dress, encode, foliage, texcoord, xyz


def panel():
    # Uneven saddle. A bilinear interpolation across all four would float.
    a,b,c,d = [[0,0,0],[0,40,500],[900,20,0],[900,170,500]]
    buf = np.zeros((6,32),dtype='u1')
    buf[:,:12] = encode([c,b,a,d,b,c],'<f4')
    buf[:,13] = 127
    buf[:,20:24] = encode([[0,2],[1,0],[0,0],[1,2],[1,0],[0,2]],'<f2')
    buf[:,-1] = 255
    return buf


class Cover(unittest.TestCase):
    def test_tracks_source_diagonal_even_on_twist(self):
        for kind,buf,faces in deck_details(panel(),False):
            x,y,z = xyz(buf).T
            u,v = x/900,z/500
            expected = 20*u+40*v+110*np.maximum(0,u+v-1)
            np.testing.assert_allclose(y,expected+1.6,rtol=0,atol=.0001)
            diag = (u+v-1)[faces]
            self.assertFalse(((diag.min(1)<-1.e-5)&(diag.max(1)>1.e-5)).any())
            a,b,c = xyz(buf)[faces].transpose(1,0,2)
            self.assertTrue(np.all(np.cross(b-a,c-a)[:,1]>0))
            self.assertTrue((buf[faces,-1].max(1)>0).all())

    def test_worn_layer_dissolves_before_the_edge(self):
        for night in (True,False):
            (_,soil,_),(_,ferns,_) = deck_details(panel(),night)
            self.assertLessEqual(soil[:,-1].max(),122)
            self.assertFalse(np.any(soil[(xyz(soil)[:,0]<100)|(xyz(soil)[:,0]>800),-1]))
            self.assertLess(ferns[abs(xyz(ferns)[:,0]-450)<65,-1].max(),195)
            self.assertGreater(ferns[:,-1].max(),150)
            self.assertTrue(np.isfinite(texcoord(ferns)).all())

    def test_day_night_share_projection(self):
        for slot in [0,1,16,40]:
            key,day,light = dress(panel(),slot,False)
            key2,night,dark = dress(panel(),slot,True)
            self.assertEqual(key,key2)
            np.testing.assert_array_equal(day,night)
            self.assertFalse(np.array_equal(light,dark))

    def test_anchored_clusters_clear_center_and_entrances(self):
        patch = np.vstack([panel() for _ in range(5)])
        for k in range(5):
            q = patch[6*k:6*(k+1)]
            q[:,:12] = encode(xyz(q)+[0,0,500*k],'<f4')
            q[:,20:24] = encode(texcoord(q)+[k,0],'<f2')
        deck = np.tile(patch,(18,1))
        shrubs,flowers = clusters(deck)
        again = clusters(deck)
        for points,repeat in zip((shrubs,flowers),again):
            self.assertGreater(len(points),5)
            np.testing.assert_array_equal(points,repeat)
            x,y,z = points.T
            self.assertTrue((np.abs(x/900-.5)>.38).all())
            self.assertTrue(((z>500)&(z<2000)).all())
            u,v = x/900,(z/500)%1
            np.testing.assert_allclose(y,20*u+40*v+110*np.maximum(0,u+v-1),atol=.0001)
        _,buf,_ = foliage(shrubs,False)
        delta = xyz(buf).reshape(2,-1,4,3)-shrubs[None,:,None,:]
        self.assertLess(delta[:,:,:,1].max(),93)
        self.assertLess(delta[:,:,:2,1].max(),0)


if __name__=='__main__':
    unittest.main()
