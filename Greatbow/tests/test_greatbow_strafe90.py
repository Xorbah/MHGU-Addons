"""Control boundaries and measured movement for the 90-tick Greatbow."""
from hashlib import sha256
from pathlib import Path
import sys
import unittest

TOOLS = Path(__file__).resolve().parents[1] / "tools"
sys.path.insert(0, str(TOOLS))
from audit_greatbow_strafe90 import strafes
from greatbow_guild_recorder import guild_recorder
from greatbow_strafe90 import StrafeHunter, ticks_left
from greatbow_strafe90_recorder import CONTROLLER, instrument


class StrafeTests(unittest.TestCase):
    def test_standard_fast_and_vault_clocks(self):
        for mode, duration in (("standard", 66), ("fast", 42), ("vault", 40)):
            marker, markers = 0, []
            while marker < 120:
                markers.append(marker)
                if mode == "vault":
                    marker += 3
                else:
                    marker += (2 if mode == "fast" else 1) + (marker % 20 < 18)
            self.assertEqual(marker, 120)
            self.assertEqual(len(markers), duration)
            self.assertEqual(markers[duration//2], 60)
            self.assertEqual(markers.count(60), 1)
            if mode == "standard":
                remaining = [ticks_left(1, n) for n in range(24)]
                remaining += [ticks_left(2, n) for n in markers]
                self.assertEqual(remaining, list(range(90, 0, -1)))

    def test_strafe_stops_on_damage_and_plant(self):
        for phase, action in ((1, (16, 2)), (2, (16, 2)), (3, (16, 2)), (4, (64, 4))):
            h = StrafeHunter(1002)
            h.observe(.1, (7, 4), 0, 1300)
            h.after_shot(.1, 4, 1, 1, (16, 0), 1300, 300, 0, 1300)
            self.assertEqual(h.evade(.1, 4, 1, 1, (16, 0), 300, 0, 0, 1300)[1], ("STICK_LEFT 9",))
            self.assertIsNone(h.evade(.2, phase, 5, 1, action, 300, 0, 0, 1300))
            self.assertIsNone(h.strafe)
            self.assertEqual(len(h.strafes), 1)

    def test_never_initiate_before_release_or_after_missed_window(self):
        h = StrafeHunter(1002)
        h.observe(.1, (2, 3), 0, 1100)
        for phase, tick in ((1, 3), (2, 116), (3, 2), (4, 0), (4, 16)):
            self.assertFalse(h.after_shot(.1, phase, tick, 2, (16, 0), 1100, 300, 0, 1100))
            self.assertIsNone(h.strafe)
        h.after_shot(.2, 4, 1, 2, (16, 0), 1100, 300, 0, 1100)
        self.assertEqual(h.evade(.2, 4, 1, 2, (16, 0), 300, 0, 0, 1100)[1], ("STICK_RIGHT 9",))
        h.observe(.3, (2, 3), 0, 1100, False)
        self.assertIsNone(h.strafe)

    def test_measure_perpendicular_to_shot_before_roll(self):
        def frame(t, z, action):
            row = [None]*23
            row[:5] = [t, action, 4, int((t-1)*30), [1, 1]]
            row[10], row[22] = [0, 0, z], 16384
            return row
        shots = [dict(shot=1, at=1)]
        data = dict(strafes=[[1.04, 1, 1, 1, "STICK_LEFT 9"]], inputs=[[1.04, "STICK_LEFT 9"]],
                    rows=[frame(1, 0, [16, 0]), frame(1.4, -128, [16, 0]), frame(1.61, -400, [1, 6])])
        strafes(shots, data)
        self.assertEqual(shots[0]["strafe"]["lateral"], 128)
        data["inputs"].clear()
        with self.assertRaisesRegex(ValueError, "Unmatched"):
            strafes(shots, data)

    def test_scope(self):
        self.assertEqual(sha256((TOOLS/"greatbow_strafe90.py").read_bytes()).hexdigest(), CONTROLLER)
        with self.assertRaisesRegex(ValueError, "Diablos"):
            guild_recorder(None, 807, arm="Strafe90")
        with self.assertRaisesRegex(ValueError, "Evade108"):
            instrument(b"unrecognized")
