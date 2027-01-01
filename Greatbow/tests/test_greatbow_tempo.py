"""Checks for optional Diablos spacing decisions and fair time denominators."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from audit_greatbow_tempo import band, engagement, settled_drift
from greatbow_cue import START
from greatbow_guild_recorder import guild_recorder
from greatbow_tempo import TempoHunter
from greatbow_tempo_recorder import instrument


def setup(motion, age, distance=1250, speed=0):
    h = TempoHunter(1002)
    h.observe(0, (2, 24), 0, distance)
    for i in range(1, round(age*40)+1):
        t = i/40
        h.observe(t, motion, speed*t, distance)
        h.face(0, distance, 0)
        h.pose((0, 0, distance), 0, {103: (0, 180, distance-300)})
    return h


def play(h, distance=1250, hp=100, slot=0, stamina=600):
    now = h.history[-1][0]
    return h.play(now, (1, 0), distance, True, stamina, "STICK_UP", 0, hp, slot, [0]*16)[1]


class TempoTests(unittest.TestCase):
    def test_stationary_rush_and_no_repeat(self):
        h = setup((7, 4), 2.35, 1980)
        self.assertIn(START, play(h, 1980))
        self.assertIsNone(h.window(2.35))
        self.assertNotIn(START, play(h, 1980))
        self.assertNotIn(START, play(setup((7, 4), 2.35, 1980, 700), 1980))

    def test_do_not_open_early_on_double_swing_or_dig(self):
        for motion in ((7, 2), (7, 8), (6, 0), (2, 7), (2, 8)):
            h = setup(motion, 2.55)
            self.assertNotIn(START, play(h))
        h = setup((7, 15), 1.35)
        self.assertIn(START, play(h))
        h.observe(1.4, (7, 15), 0, 1250, False)
        self.assertIsNone(h.window(1.4))

    def test_turn_requires_stable_motion_health_and_coating(self):
        for kwargs in (dict(hp=69), dict(stamina=370), dict(slot=3)):
            self.assertNotIn(START, play(setup((2, 3), .6), **kwargs))
        self.assertNotIn(START, play(setup((2, 3), .6, speed=500)))
        self.assertNotIn(START, play(setup((2, 3), .2)))
        h = setup((2, 3), .6)
        self.assertIn(START, play(h))
        self.assertEqual(h.armed_at, .6)
        h.cooldown = 0
        self.assertNotIn(START, play(h))

    def test_spacing_only_before_commitment(self):
        self.assertEqual(play(setup((2, 3), .6, 2500), 2500), ("STICK_UP 16",))
        self.assertEqual(play(setup((2, 3), .6, 550), 550), ("STICK_DOWNLEFT 11",))
        h = setup((7, 4), 3.0, 1150)
        self.assertIn(START, play(h, 1150))
        self.assertFalse(h.spacing)
        self.assertFalse(any(e[1] == "range input" for e in h.events))
        self.assertFalse(h.hold(3.15, 1, 5, 1))
        self.assertEqual(h.hold(3.4, 2, 20, 1), ("R 30",))

    def test_no_step_into_burrow_or_ongoing_rush(self):
        for m in ((6, 0), (7, 3), (2, 7)):
            h = setup(m, .65, 2400, 720)
            play(h, 2400)
            self.assertFalse(h.spacing)

    def test_distance_time_uses_eligible_intervals(self):
        def row(t, dist, area=7, phase=0, motion=None):
            r = [None]*19
            r[0:3] = t, [1, 0], phase
            r[5], r[7], r[8], r[9], r[12] = 100, 600, 7, area, True
            r[10], r[18] = [0, 0, 0, dist, 0, 0], motion or [2, 3]
            return r
        rows = [row(0, 550), row(.1, 750), row(.3, 1800), row(.4, 1100, area=5),
                row(.5, 1200, phase=2), row(.6, 1000, motion=[6, 0]),
                row(.7, 1550), row(1.5, 1200)]
        self.assertEqual(engagement(rows), {"close": .1, "middle": .2, "far": .1})
        self.assertEqual(engagement(rows, ready_only=False)["middle"], .3)
        self.assertEqual(band(1750), "middle")

    def test_first_draw_frame_and_independent_anchors(self):
        def frame(draw, tick, x):
            r = [None]*24
            r[1:5] = [16, 2], 2, tick, [draw]
            r[23] = (x, 1, 2)
            return r
        samples = [frame(1, 0, 10), frame(1, 1, 11), frame(1, 2, 11),
                   frame(2, 1, 20), frame(2, 2, 20)]
        self.assertEqual(settled_drift(samples), 0)
        self.assertEqual(settled_drift(samples+[frame(2, 5, 20.25)]), .25)

    def test_only_pinned_diablos(self):
        with self.assertRaisesRegex(ValueError, "only available"):
            guild_recorder(".", 807, arm="Tempo")
        with self.assertRaisesRegex(ValueError, "Unexpected Range"):
            instrument(b"unknown")
