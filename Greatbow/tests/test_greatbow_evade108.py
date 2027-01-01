"""Post-shot decisions must never change planted controls or the draw."""
from hashlib import sha256
from pathlib import Path
import sys
import unittest

TOOLS = Path(__file__).resolve().parents[1] / "tools"
sys.path.insert(0, str(TOOLS))
from audit_greatbow_evade108 import check_defenses
from greatbow_evade108 import EvadeHunter, approach
from greatbow_evade108_recorder import CONTROLLER, instrument
from greatbow_guild_recorder import guild_recorder
from greatbow_release108 import ReleaseHunter


def hunter(previous=1500, gap=1500):
    h = EvadeHunter(1002)
    h.observe(0, (7, 3), 0, previous)
    h.observe(.15, (7, 3), 0, gap)
    h.after_shot(.15, 4, 1, 1, (16, 0), gap, 250, 0, gap)
    return h


def poll(h, now=.15, tick=1, phase=4, action=(16, 0), stamina=250, shot=1, gap=1500):
    return h.evade(now, phase, tick, shot, action, stamina, 0, 0, gap)


class EvadeTests(unittest.TestCase):
    def test_only_observed_velocity(self):
        self.assertEqual(approach([], 0, 1), (0, 0))
        self.assertEqual(approach([(0, 0, 5), (.5, 5, 0)], 0, 1), (0, 0))
        self.assertEqual(approach([(0, 0, 1500), (.2, 40, 1100)], 0, 1100), (2000, 200))
        self.assertIsNone(poll(hunter(900)))
        self.assertIsNone(poll(hunter(1900), stamina=149))

    def test_early_step_never_double_spend(self):
        h = hunter(1900)
        self.assertEqual(poll(h)[1], ("B 5",))
        self.assertIsNone(poll(h, .31, 6))
        self.assertIsNone(poll(h, .48, 0, 0, (1, 56)))
        self.assertEqual(len(h.defenses), 1)

    def test_track_windup_and_wait_for_roll_boundary(self):
        h = hunter()
        self.assertIsNone(poll(h))
        self.assertEqual(poll(h, .65, 16)[1], ("STICK_LEFT 7",))
        self.assertEqual(poll(h, .76, 19)[1], ("STICK_LEFT 8",))
        h.observe(.87, (7, 3), 0, 980)
        # The gap in observations invalidates the plan.
        self.assertIsNone(poll(h, .87, 22, gap=980))
        h = hunter(1950)
        self.assertEqual(poll(h, .73, 18, gap=1000)[1], ("STICK_LEFT 16", "B 7 1"))
        self.assertIsNone(poll(h, 1.2, 0, 0, (1, 6)))
        self.assertIsNone(h.watch)

    def test_cancel_on_plant_interruption_new_shot_or_area_change(self):
        for params in [dict(phase=1), dict(phase=2), dict(phase=3), dict(action=(64, 4)),
                       dict(shot=2), dict(now=2.25)]:
            h = hunter(1900)
            self.assertIsNone(poll(h, **params))
            self.assertIsNone(h.watch)
        h = hunter(1900)
        h.observe(.2, (7, 3), 0, 1350, False)
        self.assertIsNone(poll(h, .2, 2))
        for method in ("hold", "aim", "play", "prioritize"):
            self.assertIs(getattr(EvadeHunter, method), getattr(ReleaseHunter, method))

    def test_match_issued_input_and_reject_early_roll(self):
        shots = [dict(shot=1, at=.1)]
        cmd = ["STICK_LEFT 16", "B 7 1"]
        data = dict(defenses=[[.73, 1, 4, 18, "roll", 900, 2500, 200, cmd]], inputs=[[.73, *cmd]])
        check_defenses(shots, data)
        self.assertEqual(shots[0]["responses"][0][3], "roll")
        data["defenses"][0][3] = 17
        with self.assertRaisesRegex(ValueError, "Premature"):
            check_defenses(shots, data)
        data["defenses"][0][2] = 2
        with self.assertRaisesRegex(ValueError, "outside"):
            check_defenses(shots, data)
        data["defenses"][0][2] = 4
        data["inputs"].clear()
        with self.assertRaisesRegex(ValueError, "Missing"):
            check_defenses(shots, data)

    def test_recorder_pins(self):
        self.assertEqual(sha256((TOOLS/"greatbow_evade108.py").read_bytes()).hexdigest(), CONTROLLER)
        with self.assertRaisesRegex(ValueError, "Diablos"):
            guild_recorder(None, 1006, arm="Evade108")
        with self.assertRaisesRegex(ValueError, "Release108"):
            instrument(b"unrecognized")
