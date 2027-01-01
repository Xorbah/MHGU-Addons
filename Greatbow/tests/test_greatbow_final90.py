"""Check the v0.9.0 fixed-attack damage comparison and its failure modes."""
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"tools"))
from audit_greatbow_final90 import check_power, missing_poses


class FinalCombatTests(unittest.TestCase):
    def setUp(self):
        self.before = json.loads((ROOT/"docs"/"Greatbow emergency release.json").read_text())["native_contacts"]
        # Independently captured from the native v0.9.0 validation.
        powers = (333, 413, 333, 344, 359, 404, 382, 508, 335, 359, 127, 480,
                  399, 387, 435, 354, 361, 352, 361, 347, 124, 408, 538, 353)
        self.after = [dict(r, power_per_contact=p) for r,p in zip(self.before, powers)]

    def test_count_launch_once_and_preserve_gap(self):
        def sample(shot, pose):
            row = [None]*32
            row[2], row[4], row[31] = 4 if pose else 0, [shot, shot], pose
            return row
        first = sample(1, [195,32,0])
        self.assertEqual(missing_poses([first, first, sample(2,None), sample(3,[95,32,0])]), [2])

    def test_native_damage(self):
        check_power(self.before, self.after)

    def test_unscaled_or_compounded_shot(self):
        for index in (0, 10, 20, 21, 22, 23):
            with self.subTest(index=index):
                changed = self.after.copy()
                changed[index] = self.before[index]
                with self.assertRaises(ValueError):
                    check_power(self.before, changed)
                changed[index] = dict(self.after[index], power_per_contact=self.after[index]["power_per_contact"]*2)
                with self.assertRaises(ValueError):
                    check_power(self.before, changed)

    def test_missing_or_changed_fixture(self):
        with self.assertRaises(ValueError):
            check_power(self.before, self.after[:-1])
        self.after[0]["raw"] += 1
        with self.assertRaises(ValueError):
            check_power(self.before, self.after)
