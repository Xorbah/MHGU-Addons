"""West crossing regressions. Packed room checks use local Sylvan archives."""
from field_paths import LAB_ROOT as LAB
import unittest

import numpy as np

import meadow_turf as turf
from sylvan_west import _Room, _axes, ACROSS, FORWARD, ORIGIN


def blend(s,d):
    s,d=np.broadcast_arrays(s,d)
    return turf.coverage(ORIGIN+s[...,None]*ACROSS+d[...,None]*FORWARD)


class BlendTests(unittest.TestCase):
    def test_terminal_and_left_pocket_share_one_continuous_cover(self):
        np.testing.assert_allclose(blend(np.arange(1063),0.),1.)
        # Follow the pocket edges up to the native apex. Farther right the
        # material has already started tapering back into the clearing.
        t=np.linspace(0.,1.,128)[:,None]
        s=(1.-t)*np.linspace(79.6,180.5,80)+t*50.986
        np.testing.assert_allclose(blend(s,181.468*t),1.)
        self.assertGreater(blend(70.,250.),blend(570.,250.))

    def test_feathered_edges_stay_local_and_vary_across_trail(self):
        s=np.arange(-380.,1440.,5.)
        d=np.arange(-900.,720.,5.)[:,None]
        a=blend(s,d)
        self.assertTrue(np.all((a>=0)&(a<=1)))
        self.assertEqual(a[[0,-1]].max(),0.)
        self.assertEqual(a[:,[0,-1]].max(),0.)
        self.assertLess(abs(np.diff(a,axis=0)).max(),.1)
        self.assertLess(abs(np.diff(a,axis=1)).max(),.1)
        self.assertGreater(np.ptp(blend(np.arange(0,1060),-290.)),.2)

    def test_unknown_variant_refused_before_parsing(self):
        with self.assertRaisesRegex(ValueError,'unknown lighting'):
            turf.patch(None,None,'dawn')




@unittest.skipUnless((LAB/'sylvan-field-day/mods').is_dir(),'Needs the three local Sylvan stages')
class PackedTurf(unittest.TestCase):
    def test_existing_geometry_is_intact_and_detail_is_local(self):
        from canopy_sightlines import strip_faces
        from fern_paths import archive,buffers,floor_uv,xyz
        from field import entries,MOD,mod,origins
        from landings import project
        for key in ('day','night','sync'):
            with self.subTest(key=key):
                rows=entries(LAB/('sylvan-field-'+key)/archive(key))
                night=key!='day'
                suffix='n' if night else 'd'
                def model(i):
                    return next(b for name,k,b in rows if k==MOD and name.endswith(f'm01a{i:02}'+suffix))
                a,b=model(1),model(6)
                ua,ub,stats=turf.patch(a,b,key)
                first=72 if night else 63
                path,room=_Room(a,1),_Room(b,6)
                # Reconstruct every byte of A01 with only the allowed alpha
                # edits. This also guards geometry, UVs, colours and indices.
                new=mod.parse(ua)
                for rel in (47,48,49,53,58,59):
                    j=first+rel
                    old,v=path.rows(j)
                    after=buffers(new,j)[:,-1]
                    mask=old[:,-1]!=after
                    self.assertEqual(mask.sum(),stats['area1_opacity'][str(j)])
                    self.assertTrue((old[:,-1]>=after).all())
                    self.assertTrue((turf.coverage(v[mask])>0.).all())
                    old[:,-1]=after
                self.assertEqual(bytes(path.data),ua)
                new=mod.parse(ub)
                self.assertEqual(new['mesh_list'][:-1],room.source['mesh_list'])
                for buf in ('vb','ib'):
                    self.assertTrue(new[buf].startswith(room.source[buf]))
                self.assertEqual(new['mesh_list'][-1]['alpha'],3)
                packed=buffers(new,new['meshes']-1)
                points=xyz(packed)+origins[6]
                uv=packed[:,16:20].copy().view('<f2').astype(float)
                phase=uv-floor_uv(points,416.,-np.pi/6)
                np.testing.assert_allclose(phase,np.tile([-9.419,46.426],(len(points),1)),atol=.012)
                tris=strip_faces(new,new['mesh_list'][-1])+origins[6]
                self.assertEqual(len(tris),stats['faces'])
                a0,b0,c0=tris.transpose(1,0,2)
                self.assertTrue((np.cross(b0-a0,c0-a0)[:,1]>0.).all())
                ground=turf._ground(path,room,night)
                s,d=_axes(tris.mean(1))
                centers=tris.mean(1)[(s>=-25)&(s<=1060)&(abs(d)<=80)]
                self.assertGreater(len(centers),200)
                gap=centers[:,1]-project(centers[:,[0,2]],ground,centers[:,1],90.)
                self.assertTrue(((gap>2.65)&(gap<4.3)).all())
                if key=='night':
                    words=np.frombuffer(new['ib'],'<u2',count=4*len(tris),
                                        offset=new['mesh_list'][-1]['indexStart']*2).reshape(-1,4)
                    self.check_sightlines(tris,packed[words[:,:3],23],ground)
                with self.assertRaisesRegex(ValueError,'final Sylvan'):
                    turf.patch(ua,ub,key)

    def check_sightlines(self,tris,alpha,ground):
        from canopy_sightlines import center_hits
        from verify_verdant_edges import lens
        # Recorded WestInto76 and WestOut76 cameras. Probe the long cut
        # and the perpendicular shoulder at the corner of the pale field.
        shots=[
            ([6932.99756,215.80521,-14461.71582],[7366.26953,131.47852,-14674.47070],
             [(x,y) for x in (92,99,112,126) for y in range(289,366,11)]+
             [(x,y) for x in range(110,666,17) for y in (361,369)]),
            ([6596.64063,188.08841,-14296.54980],[7029.91260,103.76172,-14509.30469],
             [(x,y) for x in range(213,596,13) for y in (245,249,251)])]
        for eye,target,pixels in shots:
            e,*_,rays=lens(dict(eye=eye,target=target,up=[.15447615,.98508036,-.07585433],
                                aspect=16/9,fov=50.))
            for x,y in pixels:
                ray=rays(np.array(x+.5),np.array(y+.5))
                def front(t):
                    shape=(len(t),3)
                    hit,facing,depth=center_hits(t,np.broadcast_to(e,shape),
                                                 np.broadcast_to(ray,shape),3500.)
                    return np.flatnonzero(hit&facing),depth
                i,depth=front(tris)
                self.assertEqual(len(i),1,(x,y))
                self.assertEqual(alpha[i].min(),255,(x,y))
                j,base=front(ground)
                self.assertLess(depth[i[0]],base[j].min(),(x,y))


if __name__=='__main__':
    unittest.main()
