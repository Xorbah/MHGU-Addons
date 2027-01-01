"""Tests of input decisions. No game or save required."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from greatbow_cue import START
from greatbow_prepared import PreparedRecovery
from greatbow_target import TargetHunter, intercept, track


class TargetTests(unittest.TestCase):
    def test_lead_decreases_near_release_and_follows_range(self):
        close = intercept(0, 650, (300, 0), 119)
        far = intercept(0, 1200, (300, 0), 119)
        early = intercept(0, 1200, (300, 0), 60)
        self.assertLess(0, close[0])
        self.assertLess(close[0], far[0])
        self.assertLess(far[0], early[0])
        self.assertEqual(intercept(0, 1200, (-300, 0), 119), (-far[0], far[1]))
        self.assertLessEqual(abs(intercept(0, 900, (1600, 0), 40)[0]), 270)

    def test_matchup_selection(self):
        from greatbow_guild import guild_hunter
        from greatbow_cue import CueHunter
        from greatbow_aim_only import AimHunter
        self.assertIs(type(guild_hunter(1006)), TargetHunter)
        for quest in (807, 1002, 206):
            self.assertIs(type(guild_hunter(quest)), CueHunter)
        self.assertIs(AimHunter.play, CueHunter.play)
        self.assertIs(AimHunter.prioritize, CueHunter.prioritize)
        self.assertIs(AimHunter.aim, TargetHunter.aim)
        self.assertIs(TargetHunter.hold, CueHunter.hold)

    def test_continuity(self):
        good = [(1., 0, 10), (1.1, 20, 10), (1.2, 40, 10)]
        self.assertAlmostEqual(track(good, 1.)[0], 200)
        self.assertIsNone(track(good, 1.01))
        for end in [(1.2, 20, 10), (1.2, 0, 10), (1.5, 40, 10),
                    (1.2, 1000, 10), (1.2, 20, 40), (1.1, 40, 10)]:
            self.assertIsNone(track(good[:2]+[end], 1.))
        for v in [(0, 300), (0, -300), (60, -1500), None]:
            self.assertEqual(intercept(0, 450, v, 30), (0, 450))

    def watch(self, quest, motion, start=0, speed=0, hunter=None):
        h = hunter or TargetHunter(quest)
        for n in range(9):
            h.observe(start+n*.04, motion, speed*n*.04, 1200)
        return h

    def test_aim_only_uses_planted_stick(self):
        h = self.watch(1006, (2, 3), speed=340)
        self.assertTrue(h.aim(0, 1100, 0, 95)[0].startswith("STICK_LEFT "))
        self.assertEqual(h.aim(120, -900, 0, 95), ())
        h.observe(.4, (2, 3), 0, 0, False)
        self.assertEqual(h.aim(700, 600, 0, 97), ())
        self.assertIsNone(h.bearing)

    def test_diablos_charge_and_burrow(self):
        h = self.watch(1002, (7, 4), speed=640)
        self.assertIsNone(h.window(.32, 900, 0))
        self.watch(1002, (2, 3), .36, hunter=h)
        self.assertEqual(h.window(.68, 900, 0), "after rush")
        self.watch(1002, (2, 7), .72, hunter=h)
        self.assertIsNone(h.window(1.04, 900, 0))
        h.below = True
        self.assertFalse(h.aim(700, 600, 0, 90))

    def test_raj_sequence_resets_on_zone_change(self):
        h = self.watch(1006, (7, 1))
        self.watch(1006, (2, 0), .36, hunter=h)
        self.assertEqual(h.window(.68, 1100, 0), "after rush")
        self.assertIsNone(h.window(.68, 1100, 360))
        h.observe(.7, (2, 0), 0, 0, False)
        self.watch(1006, (2, 0), .74, hunter=h)
        self.assertEqual(h.window(1.06, 1100, 0), "distant stop")
        h = self.watch(1006, (7, 5))
        self.assertIsNone(h.window(.32, 1100, 0))

    def test_one_draw_per_opening(self):
        h = self.watch(807, (2, 2))
        self.assertIsNone(h.window(.32, 750, 0))
        h.face(0, 1250, 0)
        args = ((16, 12), 1250, True, 690, "STICK_LEFT", 0, 100, 0, [0]*16)
        self.assertEqual(h.play(.32, *args)[1], ("STICK_UP 13", START))
        self.assertNotIn(START, h.play(7., *args)[1])

    def test_low_health_and_knockdown(self):
        h = self.watch(807, (10, 83))
        med = PreparedRecovery()
        self.assertTrue(h.prioritize(.32, (16, 12), True, 310, 0, 25, 520, 0, med))
        med.pending = .2
        self.assertFalse(h.prioritize(.32, (16, 12), True, 310, 0, 25, 520, 0, med))
        h = self.watch(1006, (2, 0))
        self.assertFalse(h.prioritize(.32, (16, 12), True, 810, 0, 25, 520, 0, med))
        self.assertNotIn(START, h.play(.32, (16, 12), 810, True, 520, "STICK_UP", 0, 25, 0, [0]*16)[1])
