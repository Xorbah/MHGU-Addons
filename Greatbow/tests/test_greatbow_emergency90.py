"""Regression coverage for the deliberate early-release field trial."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from audit_greatbow_emergency90 import annotate
from greatbow_emergency90 import instrument
from greatbow_strafe90 import ticks_left


def pose(t, phase, draw=1, shot=0, motion=None):
    row = [t, [16, 2], phase, 0, [draw, shot]] + [None]*27
    row[29] = [0]*6
    if motion:
        row[31] = [motion, 32, 0]
    return row


class EmergencyTests(unittest.TestCase):
    def test_boundary(self):
        self.assertEqual(ticks_left(2, 38), 46)
        self.assertEqual(ticks_left(2, 39), 45)
        self.assertEqual(ticks_left(2, 40), 44)

    def test_different_timelines(self):
        for mode, expected in (("standard", 39), ("fast", 60), ("landing", 63)):
            marker = 0
            for _ in range(45-24):
                marker += 3 if mode == "landing" else 1+(mode == "fast")+(marker%20 < 18)
            self.assertEqual(marker, expected)

    def test_requests_are_not_shots(self):
        rows = [pose(1,1), pose(2.55,2), pose(2.6,0), pose(5,1,2),
                pose(8,3,2), pose(8.1,4,2,1,195), pose(11,1,3,1), pose(12.7,4,3,2,95)]
        run = dict(launches=[dict(draw=2, shot=1, at=8.1), dict(draw=3, shot=2, at=12.7)])
        annotate(run, dict(rows=rows, emergencies=[[2.55,1,40], [12.52,3,40]]))
        self.assertEqual(run["timing"]["ready"], [3])
        self.assertEqual(run["timing"]["launched"], [3.1,1.7])
        self.assertEqual([s["early"] for s in run["launches"]], [False,True])
        self.assertEqual([s["requested_early"] for s in run["launches"]], [False,True])

    def test_bad_request_or_release(self):
        for rows, inputs in (([], [[1,1,38]]), ([], [[1,1,39],[1.1,1,40]]),
                             ([pose(0,1),pose(3,3),pose(3.1,4,1,1,95)], [])):
            with self.assertRaises(ValueError):
                annotate(dict(launches=[dict(draw=1,shot=1,at=3.1)]), dict(rows=rows, emergencies=inputs))

    def test_art_is_not_a_full_shot(self):
        rows = [pose(0,0), pose(1,1), pose(4,4,1,1,175)]
        rows[1][29][2] = rows[2][29][2] = 1
        run = dict(launches=[dict(draw=1, shot=1, at=4)])
        annotate(run, dict(rows=rows, emergencies=[]))
        self.assertEqual(run["launches"][0]["kind"], "art")

    def test_unrecognized_recorder(self):
        with self.assertRaises(ValueError):
            instrument(b"unknown")
