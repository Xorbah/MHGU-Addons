"""Exercise impact timing and correction evidence without running a game."""
from pathlib import Path
import unittest

from conversion_readiness import load
from verify_overlap import compare


REFERENCE = Path(__file__).with_name("fixtures") / "tandem.json"


def clock(ms):
    """Milliseconds relative to midnight on the two clients' shared clock."""
    seconds,ms=divmod(ms%86_400_000,1000)
    minutes,seconds=divmod(seconds,60)
    return f'[{minutes//60:02}:{minutes%60:02}:{seconds:02}.{ms:03}]'


def impacts(host=-30,guest=-15,melee=-28,report=5):
    return dict(melee=21,report=22,melee_amount=7,report_amount=4,
                host_contact=dict(time=clock(host),shot=False,amount=7),
                guest_contact=dict(time=clock(guest),shot=True,amount=4),
                melee_time=clock(melee),report_time=clock(report),
                contact_difference_ms=guest-host,host_difference_ms=report-melee,
                guest_to_report_ms=report-guest,corroborated=True,both_receipts=True,
                receipt_times=[clock(115),clock(118)])


def credits(melee=-28,report=5):
    return [dict(seq=21,type='hit',offset_ms=melee),dict(seq=22,type='hit',offset_ms=report)]


class TestOverlap(unittest.TestCase):
    def setUp(self):
        # Use the reduced report and real trial gates. Replace just the
        # contacts, their location evidence and the two correction events.
        self.data=load(REFERENCE)
        self.combat=self.data['combat']
        self.pairs=[impacts()]
        self.combat['damage']['overlap']['pairs']=self.pairs
        self.combat['overlap_patch']=[dict(melee=21,report=22,both_in_patch=True)]
        self.retry=dict(serial=10,time=clock(0),changed=True,newer_air_before_draw=[11],owner_numbers=credits())
        self.ground=dict(serial=20,time=clock(0),hp=200,prior_start=True,owner_numbers=credits())
        self.combat.update(flight_retry=[self.retry],ground_echo=[self.ground])
        self.air=dict(serial=10,next_serial=11,prior_air_verified=True,interrupted=False,
                      newer_publication=True,new_air_before_draw=True,verified_new_draw=True,
                      after=dict(serial=11,hp=200,same_publication=True,gap_to_target=.01))
        self.commit=dict(serial=20,hp=200,verified_owner_pose=True,paired_arm=True,
                         corroborated_decision=True,verified_first_draw=True,
                         first_draw=dict(serial=20,hp=200,same_publication=True,gap_to_target=.01))
        self.data['motion']['retry']['events']=[self.air]
        self.data['motion']['ground'].update(events=[self.commit],live_checks=1)

    def test_midnight_and_inclusive_100ms(self):
        self.pairs[0]=impacts(-100,0,-100,0)
        for event in (self.retry,self.ground):
            event['owner_numbers']=credits(-100,0)
        result=compare(self.data)
        attack,=result['attacks']
        self.assertEqual(attack['contacts'],['[23:59:59.900]','[00:00:00.000]'])
        self.assertEqual((attack['contact_gap_ms'],attack['owner_gap_ms']),(100,100))
        self.assertEqual(attack['receipts'],[clock(115),clock(118)])
        self.assertEqual(attack['amounts'],[7,4])
        self.assertEqual([e['serial'] for e in result['simultaneous_verified']],[10,20])
        self.assertTrue(all(e['simultaneous_pairs']==[(21,22)] for e in result['events']))

    def test_each_of_four_timestamps_must_be_near_the_event(self):
        # Each row remains an actual pair. Only one timestamp misses the
        # event by 1 ms, with both signs represented across midnight.
        for stamps in [(-101,-25,-99,-10),(-65,-101,-64,-99),
                       (99,65,101,76),(50,52,50,101)]:
            with self.subTest(stamps=stamps):
                self.pairs[0]=impacts(*stamps)
                result=compare(self.data)
                self.assertEqual(len(result['attacks']),1)
                self.assertTrue(all(e['advanced_on_draw'] for e in result['events']))
                self.assertEqual([e['simultaneous_pairs'] for e in result['events']],[[],[]])
                self.assertFalse(result['simultaneous_verified'])

    def test_specific_event_and_positive_time_boundary(self):
        self.pairs[0]=impacts(40,50,42,100)
        self.ground['time']=clock(-1)
        self.retry['owner_numbers']=credits(42,100)
        self.ground['owner_numbers']=credits(43,101)
        result=compare(self.data)
        self.assertEqual([e['kind'] for e in result['simultaneous_verified']],['flight_retry'])
        self.assertEqual(result['events'][1]['simultaneous_pairs'],[])

    def test_both_hit_ids_must_be_local_to_each_event(self):
        loss=credits()
        loss[1]['type']='loss'
        unrelated=credits()
        unrelated[0]['seq']=23
        for event,other in [(self.retry,self.ground),(self.ground,self.retry)]:
            for records in ([],credits()[:1],credits()[1:],loss,unrelated,
                            credits(-101,5),credits(-28,101)):
                with self.subTest(serial=event['serial'],records=records):
                    event['owner_numbers']=records
                    other['owner_numbers']=credits()
                    result=compare(self.data)
                    self.assertEqual(len(result['attacks']),1)
                    self.assertTrue(all(e['advanced_on_draw'] for e in result['events']))
                    self.assertEqual([e['serial'] for e in result['simultaneous_verified']],[other['serial']])
        self.retry['owner_numbers']=credits()[:1]
        self.ground['owner_numbers']=credits()[1:]
        self.assertFalse(compare(self.data)['simultaneous_verified'])

    def test_patch_membership_belongs_to_this_pair_and_only_gates_ground(self):
        for flag in (False,None,'absent'):
            with self.subTest(flag=flag):
                self.combat['overlap_patch']=[dict(melee=21,report=23,both_in_patch=True)]
                if flag!='absent':
                    self.combat['overlap_patch'].append(dict(melee=21,report=22,both_in_patch=flag))
                result=compare(self.data)
                self.assertEqual([e['serial'] for e in result['simultaneous_verified']],[10])
                self.assertTrue(result['events'][1]['advanced_on_draw'])
                self.assertFalse(result['events'][1]['simultaneous_pairs'])

    def test_unchanged_hold_and_unverified_draw_do_not_advance(self):
        self.retry.update(changed=False,newer_air_before_draw=[])
        self.air.update(next_serial=10,newer_publication=False,new_air_before_draw=False,
                        verified_new_draw=False,fallback_hold=True)
        self.air['after']['serial']=10
        held=compare(self.data)
        self.assertEqual(held['events'][0]['simultaneous_pairs'],[(21,22)])
        self.assertFalse(held['events'][0]['advanced_on_draw'])
        self.assertEqual([e['serial'] for e in held['simultaneous_verified']],[20])
        self.retry.update(changed=True,newer_air_before_draw=[11])
        self.air.update(next_serial=11,newer_publication=True,new_air_before_draw=True,fallback_hold=False)
        self.air['after']['serial']=11
        self.assertFalse(compare(self.data)['events'][0]['advanced_on_draw'])
        self.air['verified_new_draw']=True
        self.assertTrue(compare(self.data)['events'][0]['advanced_on_draw'])

    def test_absent_event_log_cannot_certify_hits(self):
        for event in (self.retry,self.ground):
            del event['owner_numbers']
        result=compare(self.data)
        self.assertTrue(all(e['advanced_on_draw'] for e in result['events']))
        self.assertEqual([e['simultaneous_pairs'] for e in result['events']],[[],[]])
        self.assertFalse(result['simultaneous_verified'])

    def test_ground_first_draw_must_match_commit(self):
        self.commit['first_draw']['hp']=199
        result=compare(self.data)
        self.assertEqual(result['events'][1]['simultaneous_pairs'],[(21,22)])
        self.assertFalse(result['events'][1]['advanced_on_draw'])
        self.assertEqual([e['serial'] for e in result['simultaneous_verified']],[10])

    def test_unconfirmed_or_mistimed_attacks_do_not_enter_event_matching(self):
        self.pairs[:]=[dict(impacts(),both_receipts=False),dict(impacts(),corroborated=False),
                       impacts(-51,50,-50,50),impacts(-51,49,-51,50),impacts(0,5,0,4)]
        result=compare(self.data)
        self.assertEqual(result['attacks'],[])
        self.assertFalse(result['simultaneous_verified'])
        self.assertEqual(len(result['events']),2)


if __name__=='__main__':
    unittest.main()
