"""Regression checks for the Guild defense trial recorder."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from audit_greatbow_guard import guard_events, interruptions


def sample(draw, count=0, released=0, phase=2, action=(16, 2), hp=80):
    row = [None]*30
    row[:6] = [1.0, action, phase, 10, [draw, released, 0, 0], hp]
    row[28] = count
    return row


class GuardTests(unittest.TestCase):
    def test_only_credit_same_plant(self):
        rows = [sample(1), sample(1, 1, hp=61), sample(1, 1, phase=0, action=(64, 4)),
                sample(2, 1), sample(2, 2, 1, phase=4)]
        self.assertEqual([g["released"] for g in guard_events(rows)], [False, True])

    def test_double_use(self):
        with self.assertRaisesRegex(ValueError, "Second guard"):
            guard_events([sample(1), sample(1, 1), sample(1, 2)])

    def test_lost_events(self):
        with self.assertRaisesRegex(ValueError, "counter"):
            guard_events([sample(1), sample(2, 2)])

    def test_classify_interruptions(self):
        rows = []
        for draw, phase, reaction, hp in [(1, 1, 4, 80), (2, 2, 17, 60), (3, 2, 25, 50),
                                          (4, 2, 2, 0), (5, 3, 1, 80)]:
            rows.extend([sample(draw, phase=phase), sample(draw, phase=0, action=(64, reaction), hp=hp)])
        self.assertEqual(interruptions(rows), dict(ordinary_during_pull=1, other_during_pull=1,
                                                    plant_or_hold=2, faint=1))

    def test_release_and_reaction_same_frame(self):
        self.assertEqual(interruptions([sample(1), sample(1, released=1, phase=0,
                                                             action=(64, 2))]), {})
