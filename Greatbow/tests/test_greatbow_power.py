"""Damage comparisons must use native releases and validate the original lock."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from audit_greatbow_power import label_releases
from audit_greatbow_handling import check_handling


def row(phase, shots, hits, mv=195, duration=32):
    sample = [None]*32
    sample[0:5] = [0., [16, 0], phase, 0, [1, shots, hits]]
    sample[27] = mv
    if phase == 4:
        sample[31] = [mv, duration, 0]
    return sample


def trial(hit=True):
    return dict(exit_samples=[dict(shot=1, hit=hit)], art_samples=0)


class PowerTrialTests(unittest.TestCase):
    def test_delayed_contact_after_recovery(self):
        rows = [row(2, 0, 0), row(4, 1, 0), row(4, 1, 0), row(0, 1, 1)]
        r = label_releases(trial(), rows, True)
        self.assertEqual(r["exit_samples"][0]["motion_value"], 195)
        self.assertEqual(check_handling(rows, "Power")["recovery_ticks"], {"32": 1})

    def test_no_cross_profile_or_unverified_contact(self):
        with self.assertRaisesRegex(ValueError, "ordinary release"):
            label_releases(trial(), [row(2, 0, 0), row(4, 1, 1, 185)], True)
        with self.assertRaisesRegex(ValueError, "Motion changed"):
            label_releases(trial(), [row(2, 0, 0), row(4, 1, 0), row(0, 1, 1, 185)], True)
        with self.assertRaisesRegex(ValueError, "Incomplete release"):
            label_releases(trial(), [row(2, 0, 0), row(0, 1, 1)], True)

    def test_siegebreaker_counts_one_launch_and_checks_every_contact(self):
        rows = [row(2, 0, 0), row(4, 1, 0, 130), row(4, 1, 1, 130), row(0, 1, 2, 70)]
        for sample, hp in zip(rows, (300, 300, 283, 252)):
            sample[6], sample[29] = hp, [0]*14
            sample[29][7], sample[29][12] = sample[4][2], 76
        run = dict(trial(), art_samples=1, contacts_by_release=[2])
        shot, = label_releases(run, rows, True)["exit_samples"]
        self.assertEqual(shot["contact_hp"], [17, 31])
        self.assertEqual(shot["hp_drop"], 48)
        rows[-1][29][7] = 1
        with self.assertRaisesRegex(ValueError, "Siegebreaker"):
            label_releases(run, rows, True)
        with self.assertRaisesRegex(ValueError, "piercing"):
            label_releases(trial(), rows, True)

    def test_art_counter_one_sample_before_contact(self):
        rows = [row(2, 0, 0), row(4, 1, 0, 130), row(4, 1, 0, 130),
                row(4, 1, 1, 130), row(0, 1, 2, 70)]
        for i, sample in enumerate(rows):
            sample[0], sample[6], sample[29] = i*.05, (300, 300, 300, 232, 196)[i], [0]*14
            sample[29][7], sample[29][12] = (0, 0, 1, 1, 2)[i], 76
        run = dict(trial(), art_samples=1, contacts_by_release=[2])
        shot, = label_releases(run, rows, True)["exit_samples"]
        self.assertEqual(shot["contact_hp"], [68, 36])
        rows[2][27] = 195
        with self.assertRaisesRegex(ValueError, "Siegebreaker"):
            label_releases(run, rows, True)
        rows[2][27] = 130
        rows[1][0] = -.3
        with self.assertRaisesRegex(ValueError, "Siegebreaker"):
            label_releases(run, rows, True)

    def test_recovery_cannot_be_shortened(self):
        for mv in (190, 195, 200):
            with self.assertRaisesRegex(ValueError, "Unexpected recovery"):
                check_handling([row(4, 1, 0, mv, 18)], "Power")

    def test_contact_with_another_actor_is_still_a_miss(self):
        rows = [row(2, 0, 0), row(4, 1, 1)]
        with self.assertRaisesRegex(ValueError, "Unmatched target contact"):
            label_releases(trial(False), rows, True)
        r = label_releases(trial(False), rows, True, {1: 1})
        self.assertTrue(r["exit_samples"][0]["other_contact"])
        self.assertFalse(r["exit_samples"][0]["hit"])

    def test_exhausted_miss_is_not_a_full_power_hit(self):
        for power in (False, True):
            r = label_releases(trial(False), [row(2, 0, 0), row(4, 1, 0, 132)], power)
            self.assertEqual(r["exit_samples"][0]["motion_value"], 132)
