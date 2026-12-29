"""Read-only regressions against the three pinned local Fern stages."""
import json
import unittest

import numpy as np

import canopy_camera as camp


class CampCamera(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.day,cls.others,cls.floor = camp.installed('day')
        cls.after,cls.stats = camp.patch(cls.day,'day')
        cls.model,cls.deck = camp._model(cls.day,'day')

    def test_installed_poses(self):
        for variant in camp.STAGES:
            with self.subTest(variant=variant):
                if variant=='day':
                    report = camp.verify(self.day,self.after,variant,background=self.others,floor=self.floor)
                else:
                    report = camp.survey(variant)
                json.dumps(report,allow_nan=False)
                checked = report['camera']
                self.assertTrue(checked['floor_checked'] and checked['other_rooms_checked'])
                self.assertEqual(checked['additional_corner_layers'],[])
                old,new = checked['before'],checked['after']
                self.assertEqual((old['center'],old['volume']), (0,3) if variant=='sync' else (95,111))
                self.assertEqual((new['poses'],new['center'],new['volume']),(172,0,3))
                contacts = checked['low_12deg_contacts']
                self.assertEqual([r['distance'] for r in contacts],[600,650,700])
                self.assertTrue(all(r['eye_clearance']>0>r['lower_right_clearance'] and
                                    'ground_collision' in r['parts'] for r in contacts))
                self.assertEqual(report['deck_triangles'],2524)
                self.assertEqual(report['backing']['minimum_vertical_gap'],9)
                if variant=='sync':
                    self.assertEqual(report['source_mod'],report['candidate_mod'])
                else:
                    self.assertEqual((report['changed_posts'],report['moved_vertices'],
                                      report['affected_faces'],report['changed_bytes']),(11,84,61,473))

    def test_preexisting_tint_survives(self):
        # A previous art pass can have changed a tint on a moved vertex.
        v,_,_,base,stride = camp._view(self.day,self.model,self.deck,1)
        mask,_ = camp._selection(v,1,False)
        tint = base+int(np.flatnonzero(mask)[0])*stride+stride-4
        before = bytearray(self.day)
        before[tint] ^= 1
        expected = bytearray(self.after)
        expected[tint] ^= 1
        self.assertEqual(camp.patch(bytes(before),'day')[0],bytes(expected))

    def test_wrong_variant_and_double_application_rejected(self):
        for blob,variant in ((self.day,'night'),(self.day,'unreviewed'),(self.after,'day')):
            with self.subTest(variant=variant),self.assertRaises(ValueError):
                camp.patch(blob,variant)

    def test_unwelded_overlays_and_seams_rejected(self):
        for rel in (1,8,17,20,49,51):
            with self.subTest(relative_slot=rel),self.assertRaises(ValueError):
                damaged = bytearray(self.after)
                v,_,_,_,_ = camp._view(damaged,self.model,self.deck,rel)
                mask,_ = camp._selection(v,rel,True)
                v[np.flatnonzero(mask)[0],1] += 2
                camp.verify(self.day,bytes(damaged),'day')

    def test_reject_side_effects_outside_whitelist(self):
        m = self.model
        def start(i):
            return m['offsets']['vb']+m['mesh_list'][i]['streamOff']
        for label,offset in (('native',start(0)+4), ('walk',start(self.deck)+4),
                             ('uv',start(self.deck+17)+20), ('index',m['offsets']['ib']),
                             ('lighting',start(self.deck+49)+24)):
            with self.subTest(change=label),self.assertRaises(ValueError):
                damaged = bytearray(self.after)
                damaged[offset] ^= 1
                camp.verify(self.day,bytes(damaged),'day')

    def test_bad_normals_cannot_pass_byte_mask(self):
        damaged = bytearray(self.after)
        v,n,_,_,_ = camp._view(damaged,self.model,self.deck,1)
        mask,_ = camp._selection(v,1,True)
        n[np.flatnonzero(mask)[0],0] ^= 1
        with self.assertRaisesRegex(ValueError,'slope normal'):
            camp.verify(self.day,bytes(damaged),'day')


if __name__=='__main__':
    unittest.main()
