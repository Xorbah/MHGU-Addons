"""Local static camera regression. No game client or file writes are needed."""
from hashlib import sha256
import unittest

import numpy as np

import canopy_eaves as repairs


class InputTests(unittest.TestCase):
    def test_reject_unknown_and_wrong_area(self):
        for function in (repairs.patch,repairs.patch_area5):
            for key in ('day','night','sync','unrecognized'):
                with self.assertRaises(ValueError):
                    function(b'not the original model',key)


class InstalledFern(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            import field
        except ModuleNotFoundError as exc:
            raise unittest.SkipTest(f'Local model tools unavailable: {exc}') from exc
        cls.mod=field.mod
        cls.sources={}
        cls.results={}
        for key in ('sync','night','day'):
            light='d' if key=='day' else 'n'
            stage=field.ROOT/('fern-field-'+key)/'mods/Connected Frontier/romfs/nativeNX'
            path=stage/f'arc/stage/m01{light}/a01.arc'
            if not path.is_file():
                raise unittest.SkipTest('Local Fern stage copies are required')
            rows=field.entries(path)
            for area,op in ((1,repairs.patch),(5,repairs.patch_area5)):
                original,=[b for n,t,b in rows if t==field.MOD and n.endswith(f'm01a{area:02}{light}')]
                cls.sources[key,area]=original
                cls.results[key,area]=op(original,key)
            del rows

    def test_approved_deltas_and_sync_identity(self):
        expected={('day',1):'384b5c377c44f79bc2eb671be306bb97ca8f556a47eab953a63b03c5112ae3b8',
                  ('night',1):'5d3b728c9e398f6076018ad26d5cf5361b656847fe73f5ecd078252bd28ece43',
                  ('day',5):'0aa7950ee53385bee7ce963e7ad0451fd4f1d1bee9d16026a63e04cfa85ff883',
                  ('night',5):repairs.A05['sync']}
        for pair,(blob,report) in self.results.items():
            key,area=pair
            if key=='sync':
                self.assertEqual(blob,self.sources[pair])
                self.assertEqual(report['changed_bytes'],0)
                continue
            self.assertEqual(sha256(blob).hexdigest(),expected[pair])
            self.assertEqual(report['changed_bytes'],2142 if area==1 else 302)
            op=repairs.patch if area==1 else repairs.patch_area5
            with self.assertRaises(ValueError):
                op(blob,key)

    def test_exact_repaired_geometry_per_room(self):
        from canopy_sightlines import strip_faces
        for area in (1,5):
            ref=self.mod.parse(self.sources['sync',area])
            for key in ('day','night'):
                model=self.mod.parse(self.results[key,area][0])
                source=self.mod.parse(self.sources[key,area])
                self.assertEqual(source['ib'],model['ib'])
                self.assertEqual(source['mesh_list'],model['mesh_list'])
                slots={75:66,82:73} if area==1 else repairs.DAY_SLOTS
                for night,day in slots.items():
                    slot=day if key=='day' else night
                    a=strip_faces(ref,ref['mesh_list'][night])
                    b=strip_faces(model,model['mesh_list'][slot])
                    np.testing.assert_array_equal(a,b)
                    if area==1:
                        def normals(m,i):
                            q=m['mesh_list'][i]
                            return np.ndarray((q['numVertices'],3),'i1',buffer=m['vb'],
                                offset=q['streamOff']+12,strides=(q['stride'],1))
                        np.testing.assert_array_equal(normals(ref,night),normals(model,slot))

    def test_camera_pass_order(self):
        import canopy_camera, canopy_pass
        for key in ('day','night','sync'):
            original=self.sources[key,1]
            eaves=self.results[key,1][0]
            after,_=canopy_camera.patch(eaves,key)
            fixed,report=canopy_pass.patch(after,key)
            self.assertEqual(report['changed_bytes'],2446)
            self.assertEqual(self.mod.parse(fixed)['ib'],self.mod.parse(original)['ib'])


if __name__=='__main__':
    unittest.main()
