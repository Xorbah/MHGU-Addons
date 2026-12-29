"""Synthetic camera geometry controls. No stage archive or game tools required."""
import unittest

import numpy as np

from canopy_sightlines import (BOOM, HALF, NEAR, _tiles, _trace, center_hits,
                               rectangle_hits, strip_faces)


class CanopyGeometry(unittest.TestCase):
    def test_strip_restart_and_degenerate_parity(self):
        vertices=np.column_stack((np.arange(8),np.zeros((8,2)))).astype('<f4')
        indices=np.array([2,3,4,5,5,3,4,65535, 3,4,5,6],dtype='<u2')
        m=dict(ib=indices.tobytes(),vb=vertices.tobytes())
        q=dict(vertexStart=2,streamOff=0,stride=12,numVertices=6,numIndices=len(indices),
               indexStart=0,indexValueOffset=0,prim=4)
        np.testing.assert_array_equal(strip_faces(m,q)[:,:,0],
            [[2,3,4],[4,3,5],[5,3,4],[3,4,5],[5,4,6]])

    def test_front_back_and_clip_distances(self):
        tri=np.array([[-50,-25,0],[0,30,0],[50,-25,0]],float)
        distances=np.array([NEAR-.02,NEAR,200,250,BOOM,BOOM+.01])
        tris=tri[None,:,:]+distances[:,None,None]*[0,0,1]
        tris[3]=tris[3,::-1].copy()
        eye=np.zeros((len(tris),3))
        hit,front,depth=center_hits(tris,eye,eye+[0,0,1],BOOM)
        np.testing.assert_array_equal(hit,[False,True,True,True,True,False])
        np.testing.assert_array_equal(front,[True,True,True,False,True,True])
        np.testing.assert_allclose(depth,distances)

    def test_exact_near_corner_and_coplanar_sheet(self):
        x,y,_=HALF
        local=np.array([
            [[-90,-50,0],[0,90,0],[90,-50,0]],
            [[x,y,0],[x+2,y+2,-1],[x+3,y,1]],
            [[x+.1,y,0],[x,y+.1,0],[x+1,y+1,1]],
            [[0,-7,-5],[2,7,-5],[-2,0,4]],
            [[-1,-1,.01],[1,-1,.01],[0,1,.01]],
            [[0,0,0],[0,0,0],[0,0,0]]])
        np.testing.assert_array_equal(rectangle_hits(local,HALF),[True,True,False,True,False,False])

    def test_indexed_sweep_reaches_negative_tiles_and_large_faces(self):
        eye=np.array([[-902.,0,-1801.],[-910,0,-1801.]])
        aim=eye+[0,0,BOOM]
        tri=np.array([[[-90000,-20,300],[0,90000,300],[90000,-20,300]],
                      [[5,-1,16],[6,2,16],[10,-1,16]],
                      [[1,0,100],[4,4,100],[4,-4,100]]],float)+eye[0]
        lo,hi=tri.min(1),tri.max(1)
        tiles=_tiles(lo,hi)
        self.assertEqual(tiles[1].tolist(),[0])
        hits=_trace(tri,lo,hi,tiles,eye,aim)
        self.assertEqual({(i,t) for i,t,_,depth,_ in hits if depth is not None},{(0,0),(1,0)})
        self.assertEqual({(i,t) for i,t,_,_,near in hits if near},{(0,1),(1,1)})


if __name__=='__main__':
    unittest.main()
