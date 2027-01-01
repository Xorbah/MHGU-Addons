"""Regression checks for final-second armor and recorded reactions."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from audit_greatbow_armor90 import armor_events
from greatbow_strafe90 import ticks_left


def row(t, marker, count, hp=100, draw=1, phase=2):
    sample = [0]*33
    sample[0], sample[2], sample[3], sample[4] = t, phase, marker, [draw, 0]
    sample[5], sample[32] = hp, count
    return sample


class ArmorTests(unittest.TestCase):
    def test_standard_boundary(self):
        self.assertEqual(ticks_left(2, 64), 31)
        self.assertEqual(ticks_left(2, 66), 30)
        self.assertEqual(ticks_left(2, 119), 1)

    def test_charge_variants(self):
        for mode, boundary, length in (("standard", 66, 66), ("fast", 35, 42), ("landing", 30, 40)):
            marker, samples = 0, []
            while marker < 120:
                samples.append(marker)
                marker += 3 if mode == "landing" else 1+(mode == "fast")+(marker%20 < 18)
            self.assertEqual((len(samples), samples[-30]), (length, boundary))

    def test_multi_hit_and_damage(self):
        rows = [row(0, 64, 0), row(.06, 68, 1, 76), row(.12, 72, 3, 76)]
        hits = armor_events(rows, [dict(draw=1, at=1, hit=True)])
        self.assertEqual([v["count"] for v in hits], [1, 2])
        self.assertEqual(hits[0]["hp_loss_nearby"], 24)
        self.assertTrue(all(v["hit"] for v in hits))

    def test_dont_credit_next_plant(self):
        rows = [row(0, 118, 0), row(.06, 0, 1, phase=3)]
        hit, = armor_events(rows, [dict(draw=2, at=4, hit=True)])
        self.assertFalse(hit["fired"])
        self.assertFalse(hit["hit"])

    def test_ambiguous_or_out_of_window_rejected(self):
        for first, last in ((row(0, 54, 0), row(.06, 58, 1)),
                            (row(0, 68, 0), row(.06, 68, 1, draw=2)),
                            (row(0, 68, 0), row(1, 118, 1)),
                            (row(0, 0, 0, phase=3), row(.05, 1, 1, phase=3))):
            with self.assertRaises(ValueError):
                armor_events([first, last], [])
