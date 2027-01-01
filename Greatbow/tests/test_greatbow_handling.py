"""Checks on handling recordings. No game files or saves needed."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from audit_greatbow_handling import check_handling


def sample(time, phase, tick, *, action=(16, 2), release=None, yaw=0):
    row = [None] * 32
    row[:5] = [time, list(action), phase, tick, [1, int(bool(release))]]
    row[10], row[22], row[23], row[31] = [1, 2, 3], yaw, [20, 0, 50], release
    return row


class HandlingAudit(unittest.TestCase):
    def test_same_shot_counted_once(self):
        rows = [sample(i/30, 4, i, release=(185, 18, 0)) for i in range(5)]
        self.assertEqual(check_handling(rows, "Handling")["recovery_ticks"], {"18": 1})
        with self.assertRaisesRegex(ValueError, "recovery"):
            check_handling(rows, "Precision")

    def test_no_power_in_handling_comparison(self):
        rows = [sample(1, 4, 0, release=(228, 24, 0))]
        for arm in ("Precision", "Handling"):
            with self.assertRaisesRegex(ValueError, "Damage trial"):
                check_handling(rows, arm)
        self.assertEqual(check_handling(rows, "Force")["recovery_ticks"], {"24": 1})

    def test_roll_followed_by_normal_plant(self):
        rows = [sample(0, 0, 0, action=(1, 6)), sample(.3, 1, 0), sample(.4, 1, 4)]
        result = check_handling(rows, "Handling")
        self.assertEqual((result["recent_rolls"], result["possible_fast_plants"]), (1, 0))
        rows[-1][3] = 5
        self.assertEqual(check_handling(rows, "Handling")["possible_fast_plants"], 1)
        rows[1][0], rows[2][0] = .9, 1.
        self.assertEqual(check_handling(rows, "Handling")["possible_fast_plants"], 0)

    def test_pivot_and_drift_are_independent(self):
        rows = [sample(1, 2, 10), sample(1.1, 2, 13, yaw=300), sample(1.2, 3, 1)]
        rows[-1][23][0] += .125
        stats = check_handling(rows, "Handling")
        self.assertEqual(stats["pivoted"], 1)
        self.assertEqual(stats["max_root_drift"], 0)
        self.assertEqual(stats["max_tip_drift"], .125)
