"""Offline regression of live pair selection and archived, independently drawn flight outcomes."""
from io import BytesIO
import json
from pathlib import Path
import unittest
from unittest.mock import patch

import verify_cairn_live as audit

ARCHIVE=Path(__file__).resolve().parents[2]/'Review/Expedition'


class _Bytes:
    def __init__(self,data):self.data=data
    def open(self,mode):
        if mode!='rb':raise AssertionError('Read-only fixture')
        return BytesIO(self.data)


def _bounded(folder,*ranges):
    """Feed only the archived flight intervals through the normal parser."""
    original=audit._Snapshot
    def cut(path,limit):
        if path.parent!=folder:raise AssertionError('Expected an archived path')
        with path.open('rb') as stream:
            raw=stream.read(limit)
        chunks=[]
        for start,end in ranges:
            left=raw.index(start)
            right=raw.index(end,left)
            chunks.append(raw[left:right])
        data=b''.join(chunks)
        return original(_Bytes(data),len(data))
    with patch.object(audit,'_Snapshot',cut):
        result=audit.analyze(folder)
    json.dumps(result,allow_nan=False)
    return result


class FlightEvidence(unittest.TestCase):
    def test_pair_paths(self):
        # Pure path resolution under a nonexistent root. No live client reads.
        base=ARCHIVE/'fixture-lab'
        self.assertEqual(audit._paths(base),(base/'cairn0/log.txt',base/'cairn1/log.txt',
                                             base/'cairn0/actions.csv'))
        expected=(base/'spruce0/log.txt',base/'spruce1/log.txt',base/'spruce0/actions.csv')
        for source in [base,base/'spruce0',base/'spruce1/log.txt']:
            self.assertEqual(audit._paths(source,'spruce'),expected)
        for name in ('','..','other/profile','other\\profile'):
            with self.assertRaises(ValueError):audit._paths(base,name)
        live=ARCHIVE/'Ridgeway/Live'
        self.assertEqual(audit._paths(live.parent,'spruce'),audit._paths(live))
        self.assertEqual(audit._paths(live),(live/'HunterA.txt',live/'HunterB.txt',live/'actions.csv'))

    def test_partial_final_record(self):
        data=b'[00:00:01.000] [glide-hold] 12 age 0.031 gap 322\n[00:00:01.001] [glide] 242'
        snap=audit._Snapshot(_Bytes(data),len(data))
        self.assertTrue(snap.incomplete)
        self.assertEqual(snap.read_text(),data.splitlines()[0].decode())

    def test_west_and_southern_valley(self):
        d=_bounded(ARCHIVE/'Ridgeway/Live',(b'[13:58:41.',b'[13:58:47.'),
                   (b'[14:08:24.',b'[14:08:31.'))
        self.assertFalse(d['issues'])
        west,valley=audit.summary(d)['flights']
        self.assertEqual((west['variant'],west['first'],west['draw_y']),('west',7304,228.5))
        self.assertEqual((west['verified_draws'],west['tail'],west['retry']),(62,10,[7339,7366]))
        self.assertEqual((d['retry']['unchanged_holds'],d['retry']['verified_new_draws']),(2,0))
        self.assertEqual((valley['variant'],valley['first'],valley['draw_y']),
                         ('southern_valley',24702,223.03))
        self.assertEqual((valley['air'],valley['ground'],valley['status']),(0,24804,'no_confirmation'))
        self.assertAlmostEqual(valley['timed_y']['peak'],1425.61,places=2)
        self.assertEqual(d['coverage']['verified_landings'],0)
        self.assertIn('untracked_tail',d['coverage_gaps'][0]['reasons'])

    def test_independent_lift_and_landing(self):
        d=_bounded(ARCHIVE/'Duet/Live',(b'[11:37:01.',b'[11:37:07.'))
        self.assertFalse(d['issues'] or d['coverage_gaps'])
        first,=d['departures'];landing,=d['landings']
        self.assertEqual((first['serial'],first['verified_lift'],first['draw']['y']),(10247,True,0.))
        self.assertTrue(first['first_air_evidence']['first_draw_verified'])
        self.assertEqual((landing['confirmation'],landing['verified']),(10310,True))
        self.assertGreaterEqual(len(landing['distinct_updates']),3)
        self.assertGreaterEqual(landing['confirmation_ms'],64.899)

    def test_open_flight_does_not_confirm(self):
        d=_bounded(ARCHIVE/'Duet/Live',(b'[11:37:01.',b'[11:37:04.'))
        self.assertEqual(d['coverage']['verified_landings'],0)
        self.assertFalse(d['windows'][0]['complete'])
        self.assertIn('open_flight',d['coverage_gaps'][0]['reasons'])

    def test_live_high_step_and_unpublished_retry_result(self):
        from verify_duet import _verified_extra_lift
        from glide_draws import read_draws
        live=ARCHIVE/'Cairn/Live'
        d=_bounded(live,(b'[15:38:52.',b'[15:38:58.'))
        self.assertFalse(d['issues'])
        dep,=d['departures']
        w,=d['windows']
        self.assertAlmostEqual(dep['rise'],369.51)
        self.assertTrue(dep['verified_lift'])
        self.assertEqual(dep['first_draw_after_callback']['y'],0)
        index={a.serial:a for a in read_draws(live/'HunterA.txt') if a.serial}
        self.assertTrue(_verified_extra_lift(index,6014,30,[dep]))
        for wrong in (dict(dep,verified_lift=False),dict(dep,source_verified=False),
                      dict(dep,route=dict(dep['route'],origin='unknown')),dict(dep,armed=11)):
            self.assertFalse(_verified_extra_lift(index,6014,30,[wrong]))
        self.assertFalse(_verified_extra_lift(index,6014,30,[]))
        self.assertEqual((w['air_updates'],w['verified_first_air_draws']),(56,56))
        self.assertEqual(w['all_draws']['same_publication_y']['peak'],0)
        self.assertAlmostEqual(w['all_draws']['timed_y']['peak'],248.04)
        self.assertEqual(w['untracked_tail_publications'],1)
        self.assertEqual(d['retry']['unchanged_holds'],2)
        self.assertEqual(d['retry']['verified_new_draws'],0)
        self.assertEqual(d['retry']['events'][-1]['after']['serial'],6072)
        self.assertEqual(d['landings'][0]['first_draw_after_touch']['serial'],6074)
        self.assertTrue(d['landings'][0]['verified'])

    def test_no_flight(self):
        d=audit.analyze(ARCHIVE/'Cairn/Attempt')
        self.assertGreater(d['coverage']['host_draws'],0)
        self.assertEqual(d['windows'],[])
        self.assertEqual(d['coverage']['verified_lifts'],0)
        self.assertEqual(d['coverage']['verified_landings'],0)


if __name__=='__main__':unittest.main()
