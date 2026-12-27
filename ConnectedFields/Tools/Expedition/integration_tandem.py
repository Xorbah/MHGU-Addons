"""Regression checks for the archived Tandem trial and the finish ordering exception."""
import json
import unittest
from pathlib import Path
from tandem_combat import _scan, _same_frame_finish

ARCHIVE = Path(__file__).resolve().parents[2]/'Review/Expedition/Tandem'


class TestTandem(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = json.loads((ARCHIVE/'Verification.json').read_text())
        cls.host = _scan(ARCHIVE/'Live/HunterA.txt','host')

    def test_hunt(self):
        r = self.result
        end = r['end']
        self.assertTrue(end['passed'], (end['conflicts'],end['incomplete']))
        self.assertEqual([end['faints'][s]['count'] for s in ('HunterA','HunterB')],[0,2])
        self.assertTrue(r['combat']['finish']['paired_kill_evidence'])
        self.assertEqual(r['combat']['finish']['attributed_finisher']['source'],'host_melee')
        d = r['combat']['damage']
        self.assertEqual(d['health']['owner_events'],399)
        self.assertEqual(d['health']['received'],399)
        self.assertEqual(d['overlap']['corroborated_pairs'],4)
        self.assertEqual(r['trial']['paired_attacks'],64)
        self.assertEqual(r['supplemental']['marker_5964']['status'],'match')
        self.assertEqual(d['unverified_displays'],[86])

    def test_coverage(self):
        r = self.result
        g = r['motion']['ground']
        self.assertEqual((g['live_checks'], g['commits'], g['armed_serials']),(18,0,[]))
        self.assertEqual(g['rejection_summary']['eligible_action'],0)
        retry = r['motion']['retry']
        self.assertEqual(retry['attempts'],0)
        repeat, = retry['repeat_callbacks']
        self.assertFalse(repeat['inside_age_band'])
        self.assertEqual(repeat['serial'],5777)
        self.assertEqual(len(r['landings']['flights']),2)
        for landing in r['landings']['flights']:
            self.assertEqual(landing['confirmation_status'],'verified')
            self.assertEqual(landing['extra_airborne_draws'],0)
            self.assertEqual(landing['guest']['jump_count'],0)
        self.assertEqual([w['first_rise'] for w in r['routes']['windows']],[5747,7577])

    def test_zero_marker_after_stamp(self):
        from tandem_end import post_clear_marker
        from unittest.mock import patch
        native = self.result['combat']['finish']['native']
        stamp = '[13:07:33.853] [vk] saved shots/Stamp1.png (768x432)'
        zero = '[13:06:21.157] [field-track] used 9765 hp 0 pos 330 -94 3253'
        reset = '[13:07:37.509] [field-track] sent 1 hp 0 pos 176 -255 3819'
        menus = '[13:07:37.653] [prompts] context: menus'
        def classify(lines):
            with patch('tandem_end._lines',return_value=lines):
                return post_clear_marker(None,native)
        self.assertEqual(classify([zero,stamp,reset,menus])['ms_to_menu'],144)
        for lines in ([zero,reset,menus], [zero,stamp,reset,reset,menus],
                      [zero,stamp,reset.replace('hp 0','hp 1'),menus],
                      [zero,stamp,reset,menus,'[13:07:38.100] [field-hit] sent 1 amount 6'],
                      [zero,stamp,reset,menus.replace('37.653','38.653')]):
            self.assertIsNone(classify(lines))

    def test_terminal_sequence(self):
        combat = self.result['combat']
        d, f = combat['damage'], combat['finish']
        native, zero = f['native'], f['owner_first_zero_serial']
        host = self.host
        def proof(data=d, owner=host, samples=native):
            return _same_frame_finish(data,owner,samples,zero)
        p = proof()
        self.assertEqual(p, f['balance']['same_frame_proof'])
        self.assertEqual((p['remaining'],p['full_hit'],p['excess']),(1,6,5))
        self.assertEqual(f['balance']['effective'],1280)
        self.assertFalse(d['health']['reconciled'])
        self.assertTrue(f['balance']['reconciled'])
        for k,v in [('wrong',[399]),('missing',[1]),('marker_conflicts',[10]),('guest_total',1284)]:
            with self.subTest(k=k):
                self.assertIsNone(proof(dict(d,health={**d['health'],k:v})))
        self.assertIsNone(proof(dict(d,unverified_displays=[399])))
        self.assertIsNone(proof(dict(d,post_clear_marker=None)))
        self.assertIsNone(proof(dict(d,issues=d['issues']+['unknown packet'])))
        self.assertIsNone(proof(owner=dict(host,contacts=host['contacts'][:-1])))
        self.assertIsNone(proof(owner=dict(host,contacts=host['contacts']+host['contacts'][-1:])))
        self.assertIsNone(proof(owner=dict(host,draws={})))
        self.assertIsNone(proof(samples=dict(native, first_split=None, first_joint_zero=None)))
        for offset,value in [(-2,('[13:06:20.998]',2)),(-1,('[13:06:21.120]',1)),
                             (0,('[13:06:21.107]',0)),(1,('[13:06:21.256]',1))]:
            with self.subTest(offset=offset):
                tracks = {**host['tracks'],zero+offset:value}
                self.assertIsNone(proof(owner=dict(host,tracks=tracks)))


if __name__ == '__main__':
    unittest.main()
