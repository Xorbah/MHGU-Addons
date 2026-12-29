"""Regression checks for the west Area 6 grade, with optional packed model tests."""
from pathlib import Path
import unittest

import numpy as np

import sylvan_west as west


def points(d,s,y):
    p=west.ORIGIN+np.asarray(d)[:,None]*west.FORWARD+np.asarray(s)[:,None]*west.ACROSS
    p[:,1]=y
    return p


class Grade(unittest.TestCase):
    def test_world_positions_and_duplicate_corners(self):
        self.assertEqual(len(np.unique(west.SURVEY,axis=0)),35)
        vertices=np.repeat(west.SURVEY.astype('<f4'),2,axis=0).reshape(-1,2,3)
        # A real floor loader passes a strided view into packed XYZW tuples.
        packed=np.concatenate([vertices,np.ones((*vertices.shape[:2],1),np.float32)],axis=2)
        old=packed.copy()
        result=west.grade(packed[:,:,:3])
        np.testing.assert_array_equal(packed,old)
        self.assertEqual(result.dtype,np.float32)
        self.assertEqual(result.shape,vertices.shape)
        np.testing.assert_array_equal(result[...,::2],vertices[...,::2])
        np.testing.assert_array_equal(result[:,0],result[:,1])
        self.assertTrue((result[:,:,1]!=vertices[:,:,1]).all())
        self.assertAlmostEqual(float(abs(result-vertices).max()),87.37345,places=3)
        np.testing.assert_array_equal(west.grade(result),result)

    def test_unrelated_and_stacked_surfaces_are_untouched(self):
        for delta in ([0.,-36.,0.],[.01,0.,0.],[0.,0.,.01],[0.,80.,0.]):
            untouched=west.SURVEY+delta
            np.testing.assert_array_equal(west.grade(untouched),untouched)
        self.assertEqual(west.grade(np.empty((0,3))).shape,(0,3))
        with self.assertRaisesRegex(ValueError,'XYZ'):
            west.grade(np.zeros((1,4)))

    def test_terminal_triangle_and_main_slope(self):
        # Original terminal face and its opposite native corner in world space.
        src=np.array([[7184.5498,-56.1,-15123.1172],[7624.6714,-56.1,-14156.6338],
                      [7553.8428,-33.5697,-14468.9102],[7414.0942,-82.4648,-14081.8516]])
        a,b,c,d=west.grade(src)
        np.testing.assert_allclose([a[1],b[1]],[-37.,-37.],atol=.0001)
        n=np.cross(b-a,c-a)
        n/=np.linalg.norm(n)
        self.assertGreater(n[1],.997)
        self.assertLess(abs((d-a)@n),.0001)
        distance=np.arange(-1776.,321.)
        dy=np.diff(west._height(distance))
        self.assertAlmostEqual(float(dy.min()),.074)
        self.assertAlmostEqual(float(dy.max()),.1623)
        self.assertAlmostEqual(float(west._height(-1024.9736)),-144.37765,places=4)

    def test_alpha_skins_track_the_deck_and_stop_outside_gate(self):
        d=np.array([-1975.,-1520.,-667.9,-350.,0.,280.])
        p=points(d,np.full(len(d),530.),-56.1+.11842223717*d)
        solid=west._approach(p,0)
        for slot in (47,48):
            overlay=west._approach(p+[0,1.6,0],slot)
            np.testing.assert_allclose(overlay-solid,np.tile([0,1.6,0],(len(p),1)),atol=1e-6)
        np.testing.assert_array_equal(solid[[0,-1]],p[[0,-1]])
        np.testing.assert_allclose(solid[1:-1,1],west._height(d[1:-1]))
        with self.assertRaisesRegex(ValueError,'apron'):
            west._approach(p,57)

    def test_lip_support_and_projected_leaf_ownership(self):
        from verdant_west import WEST,GRADE
        corners=np.asarray(WEST)[4:10]
        lip=corners[:,None]-180.*(GRADE**2*(2.-GRADE))[None,:,None]*[0.,1.,0.]
        moved=west._rim(lip.reshape(-1,3)).reshape(lip.shape)
        np.testing.assert_allclose(moved[:,0],west._native(corners),atol=.0001)
        np.testing.assert_array_equal(moved[:,-1],lip[:,-1])
        self.assertTrue((np.diff(moved[:,:,1],axis=1)<0).all())
        with self.assertRaisesRegex(ValueError,'lip columns'):
            west._rim(lip.reshape(-1,3)+[5,0,0])
        floor=points([-100,-100,-300],[150,350,225],[-60,-60,-75])
        layer=floor+[0.,16.,0.]
        sample=np.stack([f.mean(0) for f in (floor,layer)])+[0.,2.65,0.]
        displacement=west._follow(sample,[(floor,floor+[0,20,0]),(layer,layer-[0,9,0])],2.65)
        np.testing.assert_allclose(displacement,[20,-9])


from field_paths import LAB_ROOT as LAB


@unittest.skipUnless((LAB/'verdant-stage-night/mods').is_dir(),'Requires the local final Verdant stage archives')
class PackedGrade(unittest.TestCase):
    def test_packed_floor_and_terrain(self):
        from field import entries,MOD,mod
        from canopy_sightlines import strip_faces
        from verify_cairn_camp import ground
        from fern_paths import archive
        for key in ('day','night','sync'):
            with self.subTest(variant=key):
                source=LAB/('verdant-stage-'+key)
                rows=entries(source/archive(key))
                suffix='d' if key=='day' else 'n'
                def room(i):
                    return next(blob for name,kind,blob in rows
                                if kind==MOD and name.endswith(f'm01a{i:02}'+suffix))
                a,b=room(1),room(6)
                out1,out6,report=west.patch(a,b,key)
                for old,new in ((a,out1),(b,out6)):
                    self.assertEqual(len(old),len(new))
                    src,dst=mod.parse(old),mod.parse(new)
                    self.assertEqual(src['ib'],dst['ib'])
                    self.assertEqual(src['mesh_list'],dst['mesh_list'])
                first=63 if key=='day' else 72
                self.assertEqual(report['area1'][str(first)],45)
                new=mod.parse(out1)
                deck=strip_faces(new,new['mesh_list'][first])
                original,_=ground(source)
                adjusted=west.grade(original)
                self.assertEqual(int((original!=adjusted).any((1,2)).sum()),59)
                # The walking floor and the rendered path share the same
                # corners even though the SBC and MOD use different layouts.
                np.testing.assert_allclose(deck[182:198],adjusted[20442:20458],atol=.0002,rtol=0)
                changed=(original!=adjusted).any((1,2))
                a,b,c=adjusted[changed].transpose(1,0,2)
                n=np.cross(b-a,c-a)
                self.assertGreater(float(np.min(n[:,1]/np.linalg.norm(n,axis=1))),.83)

                # Check the later material-only finish independently of the
                # walking grade. Its triangles use the unaltered native bytes.
                import sylvan_turf as turf
                from fern_paths import buffers,xyz
                from field import origins
                path,room,painting=turf.patch(out1,out6,key)
                self.assertEqual(painting['ground_faces'],2)
                self.assertEqual(painting['leaf_faces'],8)
                painted,native=mod.parse(path),mod.parse(room)
                self.assertEqual(new['meshes']+1,painted['meshes'])
                self.assertEqual(mod.parse(out6)['meshes']+1,native['meshes'])
                np.testing.assert_array_equal(buffers(new,first),buffers(painted,first))
                mesh=native['mesh_list'][-1]
                self.assertEqual(mesh['material'],native['mesh_list'][29 if key=='day' else 17]['material'])
                native_rows,_=west._Room(out6,6).rows(29 if key=='day' else 17)
                original_rows=set(map(bytes,native_rows))
                self.assertTrue(all(bytes(row) in original_rows for row in buffers(native,-1)))
                corners=strip_faces(native,mesh)+origins[6]
                d=west._axes(corners)[1]
                np.testing.assert_allclose(corners[:,:,1],west._height(d)-1.25,atol=.002,rtol=0.)
                moss=xyz(buffers(painted,first+57))
                self.assertTrue(np.all(moss[:,1]<west._height(west._axes(moss)[1])-50.))
                with self.assertRaisesRegex(ValueError,'Sylvan clearing'):
                    turf.patch(path,room,key)


if __name__=='__main__':
    unittest.main()
