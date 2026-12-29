"""Regression tests for the optional two-sample grass pass on Meadow."""
import unittest

import numpy as np

import thicket_turf as turf


class FilterTests(unittest.TestCase):
    def test_source_over_opacity_and_sample_balance(self):
        a=np.arange(256.)
        first,last=(item.astype(float) for item in turf.split(a))
        weight=first*(1.-last/255.)
        self.assertLessEqual(abs(weight+last-a).max(),.5)
        self.assertLessEqual(abs(weight-last).max(),1.5)
        self.assertEqual(weight[0]+last[0],0.)
        self.assertEqual(weight[-1]+last[-1],255.)
        for value in (-1.,np.nan,np.inf,256.):
            with self.assertRaisesRegex(ValueError,'opacity'):
                turf.split([value])

    def test_reject_wrong_stage_before_loading_game_tools(self):
        with self.assertRaisesRegex(ValueError,'lighting'):
            turf.patch(b'',b'','winter')
        for key in turf.PINS:
            with self.assertRaisesRegex(ValueError,'original Meadow'):
                turf.patch(b'unrelated',b'unrelated',key)


def contrast(gray,offsets):
    """Bilinear half-texel survey of one repeated native tile, in memory."""
    def sample(dx,dy):
        x,y=np.meshgrid(np.arange(512)*.5+dx,np.arange(512)*.5+dy)
        i,j=np.floor(x).astype(int),np.floor(y).astype(int)
        u,v=x-i,y-j
        def line(k):
            return (1.-u)*gray[k%256,i%256]+u*gray[k%256,(i+1)%256]
        return (1.-v)*line(j)+v*line(j+1)
    tile=np.mean([sample(*delta) for delta in offsets],axis=0)
    adjacent=np.mean([np.roll(tile,shift,axis=axis)
                      for axis in (0,1) for shift in (-1,1)],axis=0)
    return tile.mean(),tile.std(),(tile-adjacent).std()


from field_paths import LAB_ROOT as LAB


@unittest.skipUnless((LAB/'meadow-field-day/mods').is_dir(),'Requires archived Meadow rooms')
class PackedFilter(unittest.TestCase):
    def test_geometry_coverage_and_native_texture(self):
        from field import entries,mod,MOD,origins
        from fern_paths import archive,buffers
        from canopy_sightlines import strip_faces
        from meadow_turf import _ground
        from test_meadow_turf import PackedTurf
        import tex
        for key in turf.PINS:
            with self.subTest(variant=key):
                rows=entries(LAB/('meadow-field-'+key)/archive(key))
                suffix='d' if key=='day' else 'n'
                def room(i):
                    return next(b for name,k,b in rows if k==MOD and name.endswith(f'm01a{i:02}'+suffix))
                a,b=room(1),room(6)
                ua,ub,stats=turf.patch(a,b,key)
                self.assertIs(a,ua)
                self.assertEqual(len(ub)-len(b),70408)
                with self.assertRaisesRegex(ValueError,'original Meadow'):
                    turf.patch(ua,ub,key)
                src,dst=mod.parse(b),mod.parse(ub)
                self.assertEqual(src['mesh_list'][:-1],dst['mesh_list'][:-1])
                self.assertEqual(src['meshes'],dst['meshes'])
                self.assertEqual(src['material_names'],dst['material_names'])
                self.assertEqual(src['envCount'],dst['envCount'])
                self.assertEqual(b[src['envelopes_off']:src['offsets']['vb']],
                                 ub[dst['envelopes_off']:dst['offsets']['vb']])
                j=src['meshes']-1
                original=src['mesh_list'][j]
                end=original['streamOff']
                self.assertEqual(src['vb'][:end],dst['vb'][:end])
                self.assertTrue(dst['ib'].startswith(src['ib']))
                vertices=buffers(src,j)
                pair=buffers(dst,j).reshape(2,*vertices.shape)
                for sample in pair:
                    np.testing.assert_array_equal(vertices[:,:16],sample[:,:16])
                    np.testing.assert_array_equal(vertices[:,20:23],sample[:,20:23])
                self.assertLess(stats['after_rms_texels'],.1*stats['before_rms_texels'])
                self.assertEqual(stats['sample_spacing_texels'],[1.25,1.25])
                tri=strip_faces(src,original)
                actual=strip_faces(dst,dst['mesh_list'][j])
                np.testing.assert_array_equal(actual,np.concatenate([tri,tri]))
                words=np.frombuffer(src['ib'],'<u2',offset=original['indexStart']*2).reshape(-1,4)
                faces=words[:,:3]
                # In addition to vertices, test 66 barycentric positions
                # per triangle where the alpha weights vary independently.
                w=np.array([(i,j,10-i-j) for i in range(11) for j in range(11-i)]).T/10.
                ref=(vertices[faces,23]/255.)@w
                lo,hi=(pair[:,:,23][:,faces]/255.)@w
                error=abs((lo*(1.-hi)+hi)-ref)
                self.assertLess(error.mean(),.001)
                self.assertLess(error.max(),.027)
                self.assertTrue((lo[ref==1.]>.99999).all())
                if key=='night':
                    # Replay the same 184 recorded crosscut and left-shoulder
                    # sightlines on the front sample, which remains opaque.
                    ground=_ground(turf._Room(a,1),turf._Room(b,6),True)
                    PackedTurf().check_sightlines(actual[:len(tri)]+origins[6],
                                                 pair[0,faces,23],ground)
                if key!='sync':
                    blob=next(b for name,_,b in rows if name.endswith(f'm01a06{suffix}-grd01_BM'))
                    pixels=tex.decode(blob)
                    self.assertEqual(pixels.shape,(256,256,4))
                    self.assertTrue((pixels[:,:,3]==255).all())
                    gray=pixels[:,:,:3].mean(2)
                    old=contrast(gray,[(0.,0.)])
                    new=contrast(gray,[-turf.OFFSET,turf.OFFSET])
                    self.assertAlmostEqual(old[0],new[0],places=6)
                    self.assertGreater(new[1],.77*old[1])
                    self.assertLess(new[2],.55*old[2])


if __name__=='__main__':
    unittest.main()
