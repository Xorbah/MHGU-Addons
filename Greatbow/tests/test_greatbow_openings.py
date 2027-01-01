"""Regression checks for the Diablos test hunter, independent of the game."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from audit_greatbow_openings import counts, hp_by_phase, plants
from greatbow_cue import START
from greatbow_guild_recorder import guild_recorder
from greatbow_diablos import DiablosHunter, RECOVERIES
from greatbow_prepared import PreparedRecovery


def observe_attack(move=4, duration=3., speed=0):
    h = DiablosHunter(1002)
    h.observe(0., (2, 3), 0, 0)
    for i in range(round(duration * 20) + 1):
        h.observe(.05 + i / 20, (7, move), speed * i / 20, 0)
    return h


def decide(h, **params):
    defaults = dict(now=h.history[-1][0], action=(1, 0), distance=1120,
                    drawn=True, stamina=600, stick="STICK_UP", height=5, hp=100,
                    slot=0, counters=[0] * 16)
    defaults.update(params)
    return h.play(**defaults)[1]


class RecoveryTests(unittest.TestCase):
    def test_quest_scope(self):
        with self.assertRaises(ValueError):
            DiablosHunter(807)

    def test_default_diablos_field_recorder(self):
        with patch("greatbow_guild_recorder.openings_recorder") as select:
            self.assertIs(guild_recorder(".", 1002), select.return_value)
            select.assert_called_once_with(".")

    def test_trial_recorder_is_scoped_and_does_not_overwrite(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(ValueError, "only available"):
                guild_recorder(folder, 807, arm="Openings")
            existing = Path(folder) / "openings.py"
            existing.write_bytes(b"other recorder")
            with self.assertRaisesRegex(ValueError, "Unexpected Diablos recorder"):
                guild_recorder(folder, 1002, arm="Openings")
            self.assertEqual(existing.read_bytes(), b"other recorder")

    def test_only_after_settling(self):
        for move, (early, late, _, _) in RECOVERIES.items():
            with self.subTest(move=move):
                self.assertNotIn(START, decide(observe_attack(move, early - .1)))
                self.assertNotIn(START, decide(observe_attack(move, early + .1, 750)))
                self.assertNotIn(START, decide(observe_attack(move, late + .1)))
                self.assertIn(START, decide(observe_attack(move, early + .1)))

    def test_only_one_input_per_attack_and_no_reuse_on_turn(self):
        h = observe_attack()
        self.assertEqual(decide(h), ("STICK_UP 13", START))
        for i in range(1, 24):
            h.observe(3.05 + i / 20, (7, 4), 0, 0)
        self.assertNotIn(START, decide(h))
        h.observe(4.25, (2, 3), 0, 0)
        self.assertNotIn(START, decide(h))
        self.assertEqual(len(h.events), 1)

    def test_fresh_turn_requires_a_valid_attack(self):
        h = observe_attack()
        h.observe(3.10, (2, 3), 0, 0)
        self.assertIn(START, decide(h))
        for move in ((6, 0), (2, 7), (7, 72), (1, 2)):
            h = observe_attack()
            h.observe(3.10, move, 0, 0)
            h.observe(3.15, (2, 3), 0, 0)
            self.assertNotIn(START, decide(h))
        h = observe_attack()
        for i in range(14):
            h.observe(3.10 + i / 20, (2, 3), 0, 0)
        self.assertNotIn(START, decide(h))

    def test_positioning_and_safety_checks(self):
        for props in (dict(hp=20), dict(stamina=300), dict(height=200), dict(distance=300),
                      dict(drawn=False), dict(slot=74), dict(action=(64, 25))):
            self.assertNotIn(START, decide(observe_attack(), **props))
        h = observe_attack()
        self.assertEqual(decide(h, distance=1900), ("STICK_UP 8",))
        self.assertIn(START, decide(h))
        h = observe_attack()
        h.below = True
        self.assertNotIn(START, decide(h))
        self.assertIsNone(h.recovery)

    def test_no_stale_motion_after_gap_or_zone_change(self):
        for present in (False, True):
            h = observe_attack()
            h.observe(3.65, (7, 4), 0, 0, present)
            for i in range(1, 8):
                h.observe(3.65 + i / 20, (7, 4), 0, 0)
            self.assertNotIn(START, decide(h))

    def test_surfacing_cue_begins_below_ground(self):
        h = observe_attack(15, .1)
        h.below = True
        self.assertNotIn(START, decide(h))
        self.assertIsNotNone(h.recovery)
        h.below = False
        for i in range(3, 34):
            h.observe(.05 + i / 20, (7, 15), 0, 0)
        self.assertIn(START, decide(h))

    def test_leave_close_range_before_planting(self):
        h = observe_attack(2, 3.15)
        self.assertEqual(decide(h, distance=520), ("STICK_DOWN 9",))
        for i in range(65, 75):
            h.observe(i / 20, (7, 2), 0, 0)
        self.assertIn(START, decide(h, distance=950))

    def test_preserve_healing_and_original_r_hold(self):
        h, healer = observe_attack(), PreparedRecovery()
        def priority(health):
            return h.prioritize(3.05, (1, 0), True, 1120, 0, health, 600, 0, healer)
        self.assertFalse(priority(30))
        self.assertTrue(priority(70))
        healer.pending = 3.
        self.assertFalse(priority(70))
        self.assertIn(START, decide(h))
        h.hold(3.3, 1, 1, 1)
        self.assertEqual(h.hold(7.6, 2, 111, 1), ("R 13",))
        self.assertFalse(h.hold(7.9, 2, 119, 1))
        self.assertFalse(h.hold(8., 3, 1, 1))



def sample(t, draw, phase, shots=0, hp=100):
    row = [None] * 19
    row[0], row[2], row[4], row[5], row[18] = t, phase, [draw, shots], hp, [7, 4]
    return row


class AttributionTests(unittest.TestCase):
    def test_match_native_draw_and_damage_only_through_release(self):
        rows = [sample(0, 0, 0), sample(.2, 1, 1), sample(.9, 1, 2),
                sample(4, 1, 0, hp=60), sample(9, 2, 1, hp=60), sample(10, 2, 2, hp=60),
                sample(14, 2, 4, 1, 60), sample(14.2, 2, 4, 1, 25)]
        choices = [[.05, "recovery input"], [5, "recovery input"]]
        seen, unused = plants(rows, [1], choices)
        self.assertEqual(unused, choices[1:])
        self.assertEqual(seen[0]["decision"], choices[0])
        self.assertEqual(seen[0]["damage_taken"], 40)
        self.assertFalse(seen[0]["released"])
        self.assertIsNone(seen[1]["decision"])
        self.assertEqual(counts(seen), dict(plants=2, releases=1, hits=1, undamaged_hits=1, hurt=1))

    def test_damage_on_release_and_misses(self):
        rows = [sample(0, 0, 0), sample(1, 1, 1), sample(5, 1, 4, 1, 50)]
        seen, _ = plants(rows, [0], [])
        self.assertEqual(counts(seen), dict(plants=1, releases=1, hits=0, undamaged_hits=0, hurt=1))
        self.assertEqual(counts(plants(rows, [1], [])[0])["undamaged_hits"], 0)

    def test_phase_losses_include_faints_and_exclude_travel(self):
        rows = [sample(i, 1, phase, hp=hp) for i, (phase, hp) in
                enumerate([(0, 125), (1, 100), (2, 80), (4, 75), (0, 50), (0, 0)])]
        for row in rows:
            row[8] = row[9] = 7
        rows[0][8] = 0
        self.assertEqual(hp_by_phase(rows), {"committed": 25, "recovery": 25, "other": 50})

    def test_reject_missing_records(self):
        with self.assertRaisesRegex(ValueError, "Skipped plant"):
            plants([sample(0, 0, 0), sample(1, 2, 1)], [], [])
        with self.assertRaisesRegex(ValueError, "Unknown release"):
            plants([sample(0, 0, 0), sample(1, 1, 1), sample(6, 1, 4, 1)], [], [])
