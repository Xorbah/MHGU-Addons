"""Boundaries for the three-monster field comparison."""
from hashlib import sha256
from pathlib import Path
import sys
import unittest

TOOLS = Path(__file__).resolve().parents[1] / "tools"
sys.path.insert(0, str(TOOLS))
from audit_greatbow_field90 import summarize
from audit_greatbow_high_rank import validate
from greatbow_field90 import FieldCue, FieldTarget, field_hunter
from greatbow_field90_recorder import CONTROLLER, instrument
from greatbow_field90_route import waypoint


class FieldComparison(unittest.TestCase):
    def test_release_clock(self):
        for quest, cls in ((807, FieldCue), (910, FieldCue), (1006, FieldTarget)):
            h = field_hunter(quest)
            self.assertIsInstance(h, cls)
            h.armed_at = 0
            self.assertEqual(h.hold(.1, 1, 0, 1), ())
            self.assertEqual(h.hold(3, 2, 118, 1), ("R 5",))
            self.assertEqual(h.hold(3.2, 4, 1, 1), ())
            self.assertEqual(h.hold(3.5, 2, 118, 2), ())
        with self.assertRaises(ValueError):
            field_hunter(1002)

    def test_committed_draw_and_direction(self):
        for shift, direction in ((80, "RIGHT"), (-80, "LEFT")):
            h = field_hunter(807)
            h.observe(.1, (7, 1), 0, 0)
            h.observe(.2, (7, 1), shift, 0)
            for phase in range(4):
                self.assertFalse(h.lateral_input(.22, phase, 4, 1, (16, 0), 0, 500))
            self.assertEqual(h.lateral_input(.3, 4, 4, 1, (16, 0), 0, 500),
                             (f"STICK_{direction} 9",))
            self.assertFalse(h.lateral_input(.32, 4, 5, 1, (16, 0), 0, 500))
            self.assertFalse(h.lateral_input(.5, 4, 8, 1, (1, 6), 0, 500))
            self.assertFalse(h.lateral_input(.6, 4, 10, 1, (16, 0), 0, 500))
            self.assertFalse(h.lateral_input(.8, 4, 15, 1, (16, 0), 0, 500))

    def test_script_and_roster(self):
        self.assertEqual(sha256((TOOLS/"greatbow_field90.py").read_bytes()).hexdigest(), CONTROLLER)
        with self.assertRaisesRegex(ValueError, "Unexpected strafe recorder"):
            instrument(b"unknown")
        d = dict(setup=dict(gear=[26, 1, 3], policy="field-1"), style=1, quest=910)
        with self.assertRaisesRegex(ValueError, "Unknown strafe trial"):
            validate(d, "", field90=True, camp_slots=[])
        d["style"] = 0
        with self.assertRaisesRegex(ValueError, "Unknown trial"):
            validate(d, "", camp_slots=[])

    def test_route_only_at_camp(self):
        row = [None]*8+[0, 2, [1778, -45, 228]]
        self.assertTrue(waypoint(row).startswith("0 "))
        row[10][2] = -900
        self.assertEqual(waypoint(row), "99 0 0")
        row[8] = 2
        row[10][2] = 0
        self.assertEqual(waypoint(row), "99 0 0")

    def test_pooled_rates_and_accuracy(self):
        def result(seconds, shots):
            return dict(kind=17, health=dict(seconds=seconds, faints=3, hp_end=900, damage=150, recovery=50),
                        together=dict(seconds=30, net=105), net_hp=100, combat_lost=75,
                        ammo=dict(releases=shots, hit_releases=1, unmatched=0, nonpreferred_first_stack=0))
        g = summarize([result(60, 1), result(180, 7)])
        self.assertEqual((g["net_per_min"], g["net_per_area_min"], g["hit_pct"]), (50, 210, 25))
        self.assertEqual(g["hunter_loss_per_area_min"], 150)
        self.assertEqual((g["gross_per_min"], g["recovered_hp"]), (75, 100))
