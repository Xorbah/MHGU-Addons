"""Input-only defense decisions and recording checks for the Guild hunter."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
from hashlib import sha256

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from greatbow_survival import Survival, impact
from audit_greatbow_survival import defense_metrics, RECORDERS
from greatbow_guild_recorder import guild_recorder

IDLE = (1, 0)


class SurvivalTests(unittest.TestCase):
    def test_range_at_start_and_late_guard(self):
        hunter = Survival(1006)
        hunter.observe_target(0, (7, 9), 990, True)
        hunter.observe_target(.2, (7, 9), 440, True)
        self.assertAlmostEqual(hunter.contact, .42)
        self.assertFalse(hunter.guard(.2, 1, 440, 240))
        self.assertFalse(hunter.guard(.27, 1, 410, 119))
        self.assertEqual(hunter.guard(.28, 1, 410, 120), ("B 5",))
        self.assertFalse(hunter.guard(.34, 1, 390, 240))
        self.assertFalse(hunter.guard(.6, 2, 300, 240))

    def test_gaps_and_zone_changes_forget_threat(self):
        hunter = Survival(1002)
        hunter.observe_target(0, (7, 4), 1200, True)
        hunter.observe_target(1.56, (7, 4), 1200, True)
        self.assertFalse(hunter.guard(1.56, 2, 1000, 300))
        hunter.observe_target(1.7, (7, 4), 1200, False)
        self.assertIsNone(hunter.contact)
        self.assertFalse(hunter.guard(3.1, 2, 1200, 300))

    def test_melee_cutoff_and_beam(self):
        h = Survival(1006)
        h.observe_target(0, (7, 70), 1900, True)
        self.assertFalse(h.guard(.6, 1, 1900, 500))
        h.observe_target(1, (7, 5), 1900, True)
        self.assertEqual(h.guard(2.42, 1, 1900, 500), ("B 5",))
        self.assertLess(impact(807, (7, 19), 700), impact(807, (7, 19), 1100))
        self.assertIsNone(impact(807, (7, 99), 700))

    def test_lateral_evade_once_and_only_if_mobile(self):
        h = Survival(1002)
        h.observe_target(0, (7, 71), 1300, True)
        def dodge(t, act=IDLE, stamina=300, last=-1):
            return h.evade(t, act, 1250, stamina, "STICK_UP", last)
        self.assertIsNone(dodge(.4))
        self.assertEqual(dodge(.8)[1], ("STICK_LEFT 8",))
        self.assertIsNone(dodge(.97, (16, 2)))
        self.assertIsNone(dodge(.97, last=.65))
        self.assertEqual(dodge(.97, stamina=100)[1], ("STICK_LEFT 8",))
        self.assertEqual(dodge(1)[1], ("STICK_LEFT 18", "B 6 2"))
        self.assertIsNone(dodge(1.05))

    def test_sheath_retreat_and_confirm(self):
        h = Survival(807)
        h.observe(0, 88, IDLE)
        def med(now, drawn=False, distance=1300, threat=False):
            return h.choose(now, 88, IDLE, drawn, distance, "STICK_UP", threat)
        self.assertEqual(med(.1, True)[1], ("Y 7",))
        self.assertFalse(med(.5, True)[1])
        self.assertEqual(med(1, distance=480)[1], ("STICK_DOWNLEFT 11",))
        self.assertFalse("Y 8" in med(2, threat=True)[1])
        self.assertEqual(med(3)[1], ("Y 8",))
        self.assertFalse(med(4)[1])
        h.observe(4.1, 88, (1, 85))
        h.observe(4.5, 138, (1, 87))
        self.assertEqual(h.used, 1)
        self.assertFalse(h.needs_heal(4.5))

    def test_interrupted_potion_respawn_and_cap(self):
        h = Survival(1006)
        h.pending = 1
        h.observe(1.1, 20, (1, 85))
        h.observe(2, 0, (64, 3))
        h.observe(3, 100, IDLE)
        self.assertIsNone(h.pending)
        self.assertEqual(h.used, 0)
        self.assertEqual(h.events[-1][1], "unconfirmed")
        h.observe(6, 75, IDLE)
        self.assertFalse(h.needs_heal(6))
        h.observe(7, 50, IDLE)
        self.assertTrue(h.needs_heal(7))
        h.used = 10
        self.assertFalse(h.needs_heal(8))

    def test_no_item_no_credit(self):
        h = Survival(807)
        h.observe(0, 30, IDLE)
        h.pending = .1
        h.observe(1, 80, IDLE)
        h.observe(6, 80, IDLE)
        self.assertEqual(h.used, 0)
        self.assertIsNone(h.pending)

    def test_audit_requires_observed_gain_and_complete_roll_interval(self):
        def sample(t, action, hp):
            row = [None] * 20
            row[0], row[1], row[5], row[8], row[9] = t, [1, action], hp, 7, 7
            row[14], row[19] = [0] * 16, [0] * 6
            return row
        rows = [sample(0, 0, 30), sample(.6, 85, 30), sample(1, 87, 80),
                sample(2, 6, 80), sample(2.3, 0, 50), sample(2.8, 6, 50)]
        events = [[.2, "drink", 30], [1, "restored", 50],
                  [2, "drink", 80], [2.8, "unconfirmed", 50]]
        r = defense_metrics(dict(rows=rows, heals=events), 0)
        self.assertEqual((r["attempts"], r["restored"]), (2, 1))
        self.assertEqual((r["rolls"], r["clean_rolls"]), (1, 0))

    def test_matchup_defaults_and_pinned_comparison(self):
        with patch.object(Path, "read_bytes", return_value=b"fixture"):
            with self.assertRaisesRegex(ValueError, "Unexpected Guild recorder"):
                guild_recorder(".", 807)
            digest = sha256(b"fixture").hexdigest()
            with patch.dict(RECORDERS, Base=digest, Defense=digest):
                self.assertEqual(guild_recorder(".", 1006).name, "defense.py")
                self.assertEqual(guild_recorder(".", 807).name, "defense.py")
                self.assertEqual(guild_recorder(".", 1002, arm="Base").name, "selected.py")
                self.assertEqual(guild_recorder(".", 807, arm="Base").name, "selected.py")
                self.assertEqual(guild_recorder(".", 1002, arm="Defense").name, "defense.py")
