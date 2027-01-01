"""Timing, approach, armor and input checks for the Guild threat policy."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"tools"))
from audit_greatbow_threat90 import decisions
from greatbow_field90 import field_hunter
from greatbow_threat90 import assess, consider, instrument


def attack(**overrides):
    inputs = dict(quest=807, motion=(7,4), age=.6, marker=39, hp=150,
                  distance=750, inward=0, across=0, height=0)
    inputs.update(overrides)
    return assess(**inputs)


class ThreatTests(unittest.TestCase):
    def test_emergency_window(self):
        self.assertIsNone(attack(marker=38))
        self.assertEqual(attack()[0], "heavy")
        self.assertIsNone(attack(marker=110))
        self.assertIsNone(attack(marker=120))
        self.assertIsNone(attack(age=.99))
        self.assertIsNone(attack(age=1.5))

    def test_armored_draw(self):
        self.assertEqual(attack(motion=(7,8), age=1.1)[0], "before armor")
        self.assertIsNone(attack(motion=(7,8), age=1.1, marker=66))
        self.assertEqual(attack(motion=(7,8), age=1.1, marker=66, hp=40)[0], "low HP")
        self.assertEqual(attack(marker=66)[0], "heavy")

    def test_same_move_has_different_timing(self):
        self.assertEqual(attack(quest=910, motion=(7,13), age=1.1, distance=1560)[0], "heavy")
        self.assertIsNone(attack(quest=1006, motion=(7,13), age=1.1, distance=1560))
        self.assertEqual(attack(quest=1006, motion=(7,54), age=1.9)[0], "heavy")
        self.assertIsNone(attack(motion=(2,4)))
        self.assertIsNone(attack(motion=(10,83)))

    def test_approach_and_miss(self):
        self.assertAlmostEqual(attack(distance=1250, inward=2000)[1], .4)
        self.assertIsNone(attack(inward=-900))
        self.assertIsNone(attack(across=1500))
        self.assertIsNone(attack(distance=1800))
        self.assertIsNone(attack(height=800))
        self.assertIsNone(attack(inward=6000))

    def test_one_release_no_rearm(self):
        for draw in (1, 2):
            h = field_hunter(807)
            h.observe(1., (7,4), 750, 0)
            h.observe(1.3, (7,4), 750, 0)
            h.observe(1.6, (7,4), 750, 0)
            def sample(now=1.6, phase=2, action=(16,2), present=True, hp=120):
                return consider(h,now,phase,39,draw,action,hp,present,750,0,0)
            self.assertIsNone(sample())
            h.active_draw = draw
            for kwargs in (dict(present=False), dict(hp=0), dict(phase=1), dict(phase=3),
                           dict(now=1.8), dict(action=(64,4))):
                self.assertIsNone(sample(**kwargs))
                self.assertEqual(h.active_draw, draw)
            event = sample()
            self.assertEqual(event["reason"], "heavy")
            self.assertIsNone(sample())
            self.assertEqual(h.hold(1.7, 2, 46, draw), ())
            data = dict(threats=[event], emergencies=[[1.6,draw,39]], renewals=[])
            run = dict(launches=[], quest=807)
            self.assertEqual(decisions(run, data)[0]["outcome"], "interrupted")
            run["launches"] = [dict(draw=draw, at=1.82, kind="emergency", hit=True)]
            data["rows"] = [[t,None,None,None,None,hp] for t,hp in
                            [(1.53,130),(1.65,90),(1.82,90),(1.92,60)]]
            self.assertEqual(decisions(run, data)[0]["hp_lost_before_launch"], 30)
            data["renewals"].append([1.85,draw])
            with self.assertRaises(ValueError):
                decisions(run, data)

    def test_unknown_recorder(self):
        with self.assertRaises(ValueError):
            instrument(b"unrecognized")
