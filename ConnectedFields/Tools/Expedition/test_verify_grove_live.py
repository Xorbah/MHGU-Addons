"""Offline regression cases for verify_grove_live. Run with python -B test_verify_grove_live.py."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import verify_grove_live as grove


OWNER = """[23:59:59.900] [field-track] sent 1 hp 7 pos 1 2 3
[23:59:59.990] [field-hit] sent 1 amount 7
[23:59:59.990] [field-track] sent 2 hp 0 pos 1 2 3
[00:00:00.040] [field-track] sent 3 hp 0 pos 1 2 3
"""
GUEST = """[23:59:59.910] [field-track] used 1 hp 7 pos 1 2 3 native 7 1 2 3
[00:00:00.010] [field-hit] received 1 amount 7
"""
NATIVE = """host_runs,guest_runs,host_monsterHP,guest_monsterHP,host_frame,guest_frame,host_monsterRoom,guest_monsterRoom,host_time,guest_time,host_interval,guest_interval
1,0,7,7,8,8,1,1,1.0,1.0,0.03,0.03
1,0,0,0,9,9,1,1,1.1,1.1,0.03,0.03
"""


class GroveEvidence(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.live = Path(tmp.name)/'Live'
        self.live.mkdir()
        # Missing metadata and binaries should remain unknown. Never read installed builds.
        self.enterContext(patch.multiple(grove, LAB=self.live, REVIEW=self.live,
                                         STAGE=self.live/'stage', MODULE=self.live/'module'))

    def records(self, owner, guest):
        (self.live/'HunterA.txt').write_text(owner, encoding='utf-8')
        if guest is not None:
            (self.live/'HunterB.txt').write_text(guest, encoding='utf-8')

    def read(self, owner=OWNER, guest=GUEST, native=NATIVE):
        self.records(owner, guest)
        if native is not None:
            (self.live/'observations.csv').write_text(native, encoding='utf-8')
        report = grove.analyze(self.live)
        json.dumps(report, allow_nan=False)
        return report

    def test_finisher_before_zero_and_receipt_after_midnight(self):
        report = self.read()
        terminal = report['terminal']
        self.assertEqual(terminal['status'], 'no_later_owner_hit_in_snapshot')
        self.assertEqual(terminal['last_before_zero']['seq'], 1)
        self.assertEqual(terminal['observed_zero_span_ms'], 50)
        self.assertEqual(terminal['earlier_numbers_received_after_zero'],
                         [dict(seq=1, time='[00:00:00.010]')])
        self.assertEqual(terminal['post_zero_owner_hits'], [])
        self.assertIsNone(terminal['guard_activation_observed'])
        self.assertEqual(report['status'], 'missing_actor_draws')
        self.assertNotEqual(report['finish']['status'], 'complete_evidence')

    def test_owner_order_breaks_same_millisecond_tie_even_without_receipt(self):
        owner = OWNER.replace('[00:00:00.040]',
                              '[23:59:59.990] [field-hit] sent 2 amount 11\n[00:00:00.040]')
        terminal = self.read(owner)['terminal']
        self.assertEqual(terminal['status'], 'owner_hit_sent_after_zero')
        self.assertEqual([e['seq'] for e in terminal['post_zero_owner_hits']], [2])
        self.assertEqual(terminal['last_before_zero']['seq'], 1)

    def test_neutral_loss_is_separate_and_wrong_receipt_is_not_corroboration(self):
        owner = OWNER + '[00:00:00.045] [field-loss] sent 2 amount 3\n'
        for guest in (GUEST.replace('amount 7', 'amount 6'), GUEST.replace('field-hit', 'field-loss')):
            with self.subTest(guest=guest):
                terminal = self.read(owner, guest)['terminal']
                self.assertEqual(terminal['status'], 'receipts_or_health_unreconciled')
                self.assertEqual(terminal['post_zero_owner_hits'], [])
                self.assertEqual([e['amount'] for e in terminal['post_zero_neutral']], [3])
                self.assertEqual(terminal['earlier_numbers_received_after_zero'], [])

    def test_missing_guest_stops_before_pair_claims(self):
        report = self.read(guest=None, native=None)
        self.assertEqual(report['status'], 'missing_logs')
        self.assertIn('HunterB.txt', report['missing'])
        self.assertFalse(report['identity']['current_files_match'])
        self.assertFalse(report['identity']['both_expected_paths_and_loads'])
        for field in ('terminal', 'damage', 'ground', 'flight'):
            self.assertNotIn(field, report)

    def test_missing_native_evidence_and_split_finish(self):
        for native in (None, NATIVE.replace('1,0,0,0,9', '1,0,0,7,9')):
            with self.subTest(native=native):
                terminal = self.read(native=native)['terminal']
                self.assertEqual(terminal['status'], 'incomplete_or_conflicting_native_finish')
                self.assertFalse(terminal['native_finish_supported'])

    def test_partial_last_record_cannot_supply_zero(self):
        owner = '\n'.join(OWNER.splitlines()[:3])
        report = self.read(owner)
        self.assertTrue(report['snapshots']['HunterA.txt']['partial_final_line'])
        self.assertEqual(report['counts']['HunterA']['field-track'], 1)
        self.assertEqual(report['terminal']['status'], 'no_owner_zero_marker')

    def test_release_overlap_requires_both_displays_and_adjacent_owner_draws(self):
        owner = """[23:59:59.980] [glide] 17 3.00 1 2 3 17
[23:59:59.990] [field-hit] sent 1 amount 3
[23:59:59.990] [damage] melee 3 target host tone 0
[00:00:00.005] [field-hit] sent 2 amount 4
[00:00:00.005] [damage] report 4 target host tone 1
[00:00:00.010] [glide] 18 3.03 1 2 3 10
"""
        guest = """[00:00:00.015] [damage] confirmed 3 target guest tone 1
[00:00:00.015] [field-hit] received 1 amount 3
[00:00:00.020] [damage] confirmed 4 target guest tone 0
[00:00:00.020] [field-hit] received 2 amount 4
"""
        for case, h, g, receipts, shared in (
                ('paired', owner, guest, 1, 1),
                ('missing receipt', owner, guest.rsplit('[00:00:00.020]', 1)[0], 0, 0),
                ('wrong tone', owner, guest.replace('tone 0', 'tone 1'), 0, 0),
                ('receipt at 750 ms', owner, guest.replace('00:00:00.020', '00:00:00.755'), 1, 1),
                ('receipt at 751 ms', owner, guest.replace('00:00:00.020', '00:00:00.756'), 0, 0),
                ('missing draw', owner.replace('18 3.03', '19 3.03'), guest, 1, 0)):
            with self.subTest(case=case):
                self.records(h, g)
                audit = grove.duet_damage.audit(self.live)
                damage = grove._damage(audit)
                self.assertEqual(damage['pairs_within_100ms'], 1)
                self.assertEqual(damage['pairs_with_both_receipts'], receipts)
                self.assertEqual(damage['both_receipts_same_draw_interval'], shared)
                self.assertEqual(audit['overlap']['corroborated_pairs'], 0)
                if shared:
                    self.assertEqual(damage['examples'][0]['host_difference_ms'], 15)
                    self.assertEqual(damage['examples'][0]['same_draw_interval'], [17, 18])


if __name__ == '__main__':
    unittest.main()
