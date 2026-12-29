"""Tests for the isolated Guild controller. No game or test saves required."""
import sys
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from greatbow_precision import PRECISION, PrecisionHunter
from greatbow_prepared import PreparedRecovery


class TimingTests(unittest.TestCase):
    def setUp(self):
        self.h = PrecisionHunter(807)
        self.med = PreparedRecovery()
        self.args = dict(now=10., action=(16, 12), drawn=True, distance=800, height=0,
                         hp=25, stamina=600, slot=0)

    def observe(self, motion, start, end=10.):
        for k in range(round((end-start)*20)+1):
            self.h.observe(start+k*.05, motion, 30, 50)

    def priority(self, **changes):
        return self.h.prioritize(**{**self.args, **changes}, healer=self.med)

    def play(self, **changes):
        return self.h.play(**{**self.args, **changes}, stick="STICK_UP", counters=[0]*16)[1]

    def test_full_length_and_mid_window(self):
        button, frames, lead = PRECISION.split()
        self.assertEqual((button, lead), ("R", "10"))
        self.assertTrue(all(0 <= (int(frames)+j)//2-144 < 7 for j in range(-5, 6)))
        self.observe((10, 83), 9.6)
        self.assertEqual(self.play(hp=100)[-1], PRECISION)
        self.assertEqual(self.h.technique_input(10., 3, 25, 1, 0, [0]*16, 800, 700), ())

    def test_one_low_health_draw_on_knockdown(self):
        self.observe((10, 83), 9.6)
        self.assertTrue(self.priority())
        self.assertEqual(self.play(), ("STICK_UP 13", PRECISION))
        self.assertFalse(self.priority(now=11.))
        self.assertEqual(len(self.h.events), 1)

    def test_dont_commit_into_beam_or_neutral_turn(self):
        self.h = PrecisionHunter(1006)
        self.observe((7, 5), 9.)
        self.assertFalse(self.priority())
        self.assertNotIn(PRECISION, self.play())
        self.h = PrecisionHunter(1006)
        self.observe((2, 3), 9.)
        self.assertFalse(self.priority())
        self.assertNotIn(PRECISION, self.play())

    def test_heal_first_on_critical_recovery_unless_retrying(self):
        self.h = PrecisionHunter(1006)
        self.observe((7, 5), 7.9)
        self.assertFalse(self.priority())
        self.med.retry = 11
        self.assertTrue(self.priority())
        self.assertIn(PRECISION, self.play())

    def test_never_override_drink_or_reuse_plan(self):
        self.observe((10, 83), 9.6)
        self.assertTrue(self.priority())
        self.med.pending = 9.8
        self.assertFalse(self.priority())
        self.assertNotIn(PRECISION, self.play())
        self.med.pending = None
        self.assertTrue(self.priority())
        self.assertNotIn(PRECISION, self.play(now=10.3))

    def test_range_and_resource_checks(self):
        self.observe((10, 83), 9.6)
        for case in (dict(hp=0), dict(hp=85), dict(stamina=395), dict(distance=150),
                     dict(distance=1201), dict(height=200), dict(drawn=False), dict(slot=1),
                     dict(action=(64, 2))):
            self.assertFalse(self.priority(**case), case)


from greatbow_cue import CueHunter, START


class CueTests(unittest.TestCase):
    def test_no_renewal_until_ordinary_plant(self):
        h = CueHunter(807)
        self.assertEqual(h.hold(3., 2, 78, 1), ())
        h.armed_at = 4.
        self.assertEqual(h.hold(4.33, 1, 1, 1), ())
        self.assertEqual(h.hold(4.6, 1, 8, 1), ("R 30",))
        self.assertEqual(h.hold(4.65, 1, 9, 1), ())
        self.assertEqual(h.hold(9., 2, 116, 1), ("R 8",))
        self.assertEqual(h.hold(9.1, 2, 119, 1), ())
        self.assertEqual(h.hold(9.3, 3, 1, 1), ())
        self.assertEqual(h.hold(9.6, 1, 3, 2), ())

    def test_one_press_from_overlapping_inputs(self):
        # Replay the pad at 30 to 60 fps with a 30 Hz combat clock.
        for fps in (30, 40, 48, 60):
            h = CueHunter(1006)
            h.armed_at = 0
            until = int(START.split()[1])
            for frame in range(400):
                ticks = frame * 30 // fps
                if frame >= until:
                    break
                if frame % 2:
                    continue
                cmd = h.hold(frame/fps, 1 if ticks < 24 else 2, ticks if ticks < 24 else ticks-24, 1)
                if cmd:
                    until = max(until, frame+int(cmd[0].split()[1]))
            self.assertIn(ticks, range(144, 151), fps)

    def test_cancel_on_reaction_or_missing_plant(self):
        h = CueHunter(807)
        h.armed_at = 0.
        h.hold(.2, 1, 1, 1)
        self.assertFalse(h.hold(.5, 1, 10, 1, False))
        self.assertFalse(h.hold(.8, 1, 18, 1))
        h.armed_at = 1.
        self.assertFalse(h.hold(4., 1, 1, 2))
        self.assertFalse(h.hold(4.5, 1, 16, 2))


if __name__ == "__main__":
    unittest.main()
