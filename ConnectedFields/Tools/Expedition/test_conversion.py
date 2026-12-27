"""No game or emulator required. Mutations here are in-memory negative controls."""
from copy import deepcopy
import math
from pathlib import Path
import unittest
from unittest.mock import patch

from conversion_camera import cases, intersects, review, volume
from conversion_readiness import inventory, load, source, trial


FIXTURES = Path(__file__).with_name("fixtures")
SURVEY = FIXTURES / "survey.json"
REFERENCE = FIXTURES / "tandem.json"


class Inventory(unittest.TestCase):
    def setUp(self):
        self.maps = load(SURVEY)

    def test_preserves_physical_gates_and_light(self):
        data = inventory(self.maps)
        self.assertEqual(len(self.maps),data['totals']['parsed'])
        plans = [case for stage in self.maps for case in cases(stage)]
        self.assertEqual(len(plans),len(set(plans)))
        self.assertEqual(len(plans),data['totals']['planned_views'])
        m = next(s for s in self.maps if s['stage']=='m22')
        self.assertEqual([[6,1]],source(m)['gate_review']['missing_arrival'])
        variants = {(a,i,b,v) for _,_,a,i,b,v,_ in cases(m) if (a,b)==(6,4)}
        self.assertEqual(len(variants),2)
        self.assertIn((6,1,4,1),variants)

    def test_complete_plan_starts_with_no_transferred_results(self):
        from conversion_readiness import worklist
        plan = worklist(self.maps)
        self.assertEqual(len(plan['stages']),len(self.maps))
        for stage in plan['stages']:
            self.assertEqual(len(stage['camera_cases']),stage['planned_views'])
            self.assertTrue(all(c[0]==stage['stage'] for c in stage['camera_cases']))
            self.assertEqual(stage['flight_routes'],[])
            self.assertIsNone(stage['live_evidence'])

    def test_missing_duplicate_or_reversed_gate(self):
        for mutation in ('drop','duplicate','wrong_return'):
            m = deepcopy(self.maps[0])
            if mutation=='drop':
                m['gates'].pop()
            elif mutation=='duplicate':
                m['gates'].append(m['gates'][0])
            else:
                m['gates'][0]['reverse'] = [2,0]
            with self.assertRaises(ValueError):
                source(m)

    def test_never_infer_missing_stage_data(self):
        data = inventory([dict(stage='m99',issues=['unsupported records'])])
        self.assertEqual(data['totals']['parsed'],0)
        self.assertEqual(data['stages'][0]['status'],'parser review')


class Camera(unittest.TestCase):
    corners = [(-1,-1,0),(1,-1,0),(1,1,0),(-1,1,0)]
    focus = (0,0,10)
    clear = [(5,3,1),(7,3,1),(6,5,2)]

    def test_whole_face_with_all_vertices_outside(self):
        p = volume(self.corners,self.focus)
        triangle = [(-2,-2,2),(2,-2,2),(0,3,2)]
        self.assertTrue(intersects(p,triangle))
        self.assertTrue(intersects(p,triangle[::-1]))
        self.assertFalse(intersects(p,self.clear))
        self.assertFalse(intersects(p,[(x,y,-1) for x,y,z in triangle]))
        self.assertFalse(intersects(p,[(x,y,11) for x,y,z in triangle]))

    def test_off_axis_panel_and_coplanar_corner(self):
        p = volume(self.corners[::-1],self.focus)
        self.assertTrue(intersects(p,[(.6,0,1),(2,-1,1),(2,1,1)]))
        self.assertTrue(intersects(p,[(1,1,0),(2,1,0),(1,2,0)]))
        self.assertFalse(intersects(p,[(1.01,1,0),(2,1,0),(1.01,2,0)]))

    def test_invalid_geometry(self):
        q = self.corners
        for corners in ([q[0],q[2],q[1],q[3]],q[:3]+[(0,1,2)],q[:3]+[q[2]]):
            with self.assertRaises(ValueError):
                volume(corners,self.focus)
        with self.assertRaises(ValueError):
            volume(q,(0,0,0))
        with self.assertRaises(ValueError):
            intersects(volume(q,self.focus),self.clear[:2]+[(math.nan,0,2)])

    def test_unreviewed_blocked_and_wrong_variants(self):
        stage = load(SURVEY)[0]
        key = list(next(cases(stage)))
        view = dict(case=key,corners=self.corners,focus=self.focus,
                    faces=[dict(part='panel',xyz=self.clear)])
        manifest = dict(stage=stage['stage'],views=[view])
        def run():
            return review(stage,manifest,Path('.'))
        self.assertEqual(len(run()['unreviewed']),1)
        view.update(review='clear',image='no-such-file.png')
        self.assertEqual(run()['reviewed_clear'],0)
        with patch('conversion_camera._capture',return_value=True):
            self.assertEqual(run()['reviewed_clear'],1)
        view['review']='blocked'
        self.assertEqual(len(run()['blocked']),1)
        view['review']='clear'
        view['faces'][0]['xyz']=[(.5,0,1),(2,-1,1),(2,1,1)]
        self.assertEqual(run()['blocked'][0]['parts'],['panel'])
        manifest['views'].append(view)
        with self.assertRaises(ValueError):
            run()
        manifest['views'].pop()
        key[5]+=1
        with self.assertRaises(ValueError):
            run()


class TwoClients(unittest.TestCase):
    def setUp(self):
        self.report = load(REFERENCE)
        self.motion = self.report['motion']
        self.combat = self.report['combat']

    def test_frontier_reference_without_assuming_recovery(self):
        out = trial(self.report)
        self.assertEqual((out['paired_requests'],out['actual_pairs'],out['distinct_shots']),(64,4,3))
        self.assertEqual((out['paired_requests_in_patch'],out['actual_pairs_in_patch']),(13,0))
        self.assertEqual(out['verified_ground'],[])
        self.assertEqual(out['retry_advances'],[])
        self.assertEqual((out['raw_damage'],out['overkill'],out['effective_damage']),(1285,5,1280))
        self.assertFalse(out['strict_ledger'])
        self.assertTrue(out['quest_evidence_complete'])

    def test_menu_reset_requires_complete_raw_combat_receipts(self):
        data = load(FIXTURES / "ridgeway.json")
        out = trial(data)
        self.assertTrue(out['post_clear_receipts_verified'])
        self.assertTrue(out['quest_evidence_complete'])
        self.assertFalse(out['strict_ledger'])
        self.assertEqual(out['first_rise_y_errors'],[228.5,223.03])
        self.assertEqual((out['actual_pairs'],out['distinct_shots']),(10,9))
        self.assertEqual((out['retry_attempts'],out['retry_advances']),(2,[]))
        d = data['combat']['damage']
        end = data['end']
        for parent,key,value in [(d,'post_clear_marker',None),(d,'issues',d['issues']+['extra']),
            (d,'unverified_displays',[502]),(d['health'],'missing',[5]),(d['health'],'wrong',[4]),
            (d['health'],'marker_conflicts',[6]),(d['health'],'received',501),
            (d['health'],'guest_total',1399),(end,'post_clear_marker',None),(end,'passed',False)]:
            with self.subTest(key=key):
                original = parent[key]
                parent[key]=value
                self.assertFalse(trial(data)['quest_evidence_complete'])
                parent[key]=original

    def test_contact_requires_both_receipts(self):
        for p in self.combat['damage']['overlap']['pairs']:
            p['both_receipts']=False
        self.assertEqual(trial(self.report)['actual_pairs'],0)

    def test_shadow_and_injected_observations_are_not_natural(self):
        self.report['routes']['shadow']=['test']
        with self.assertRaises(ValueError):
            trial(self.report)
        self.report['routes']['shadow']=[]
        self.combat['damage']['stalls']['events']=[dict(source='injected')]
        with self.assertRaises(ValueError):
            trial(self.report)

    def test_retry_requires_new_commit_and_first_draw(self):
        retry = dict(serial=11,prior_air_verified=True,newer_publication=True,new_air_before_draw=True,
                     verified_new_draw=True,interrupted=False,next_serial=12,
                     after=dict(same_publication=True,serial=12,hp=200,gap_to_target=.01))
        self.motion['retry']['events']=[retry]
        self.combat['flight_retry']=[dict(serial=11,newer_air_before_draw=[12])]
        self.assertEqual(trial(self.report)['retry_advances'],[11])
        for key in ('prior_air_verified','newer_publication','new_air_before_draw','verified_new_draw'):
            retry[key]=False
            self.assertFalse(trial(self.report)['retry_advances'])
            retry[key]=True
        retry['after']['serial']=11
        self.assertFalse(trial(self.report)['retry_advances'])

    def test_ground_requires_live_arm_commit_and_matching_first_draw(self):
        event = dict(serial=8,hp=321,verified_owner_pose=True,paired_arm=True,corroborated_decision=True,
                     verified_first_draw=True,first_draw=dict(serial=8,hp=321,same_publication=True,gap_to_target=.01))
        self.motion['ground']['events']=[event]
        context = dict(serial=8,hp=321,prior_start=True,owner_numbers=[])
        self.combat['ground_echo']=[context]
        self.assertEqual(trial(self.report)['verified_ground'],[8])
        self.assertFalse(trial(self.report)['ground_with_both_hits'])
        pair = self.combat['overlap_patch'][0]
        pair['both_in_patch']=True
        context['owner_numbers']=[dict(seq=pair[k],type='hit',offset_ms=0) for k in ('melee','report')]
        self.assertEqual(trial(self.report)['ground_with_both_hits'],[8])
        context['owner_numbers'][0]['offset_ms']=101
        self.assertFalse(trial(self.report)['ground_with_both_hits'])
        event['first_draw']['hp']=320
        self.assertFalse(trial(self.report)['verified_ground'])
        self.combat['ground_echo']=[]
        with self.assertRaises(ValueError):
            trial(self.report)

    def test_no_clear_without_paired_zero_rewards_or_overkill_evidence(self):
        cases = [(self.combat['finish']['native'],'first_joint_zero',None),
                 (self.combat['finish']['balance'],'same_frame_proof',None),
                 (self.report['end']['checks'],'HunterB_Rewards',False),
                 (self.report['end'],'paired_town',False),
                 (self.combat['damage']['health'],'missing',[4])]
        for parent,key,changed in cases:
            original = parent[key]
            parent[key] = changed
            self.assertFalse(trial(self.report)['quest_evidence_complete'],key)
            parent[key] = original


if __name__=='__main__':
    unittest.main()
