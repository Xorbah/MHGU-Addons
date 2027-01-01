"""Regression cases for direction and impact attribution."""
from hashlib import sha256
from math import cos, sin, tau
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from audit_greatbow_direction90 import direction, movement, travel_limit
from audit_greatbow_strafe90 import strafes
from greatbow_direction90 import POLICY, instrument
from greatbow_handoff90 import release_pivot


def frame(tick, distance, yaw=55091, stick=0, strength=127, action=(16, 0)):
    a = tau*yaw/65536
    return [tick/30, 1, tick, list(action), stick, strength,
            [distance*cos(a), 0, -distance*sin(a)], [0, sin(a/2), 0, cos(a/2)], yaw]


class DirectionTests(unittest.TestCase):
    def test_counter_advanced_before_pose(self):
        def row(t, act, phase, tick):
            sample = [None]*23
            sample[:5] = [t, act, phase, tick, [2, 2]]
            sample[10], sample[22] = [0, 0, 0], 0
            return sample

        shots = [dict(shot=1, at=0), dict(shot=2, at=1)]
        rows = [row(1, [16, 2], 3, 3), row(1.032, [16, 0], 4, 1)]
        data = dict(rows=rows, strafes=[[1.032, 2, 1, 1, "STICK_LEFT 9"]],
                    inputs=[[1.032, "STICK_LEFT 9"]])
        strafes(shots, data)
        self.assertEqual(shots[1]["strafe"]["first_tick"], 1)
        # A batched emergency release can publish the recovery record
        # one sample before the action transitions to the firing pose.
        data["rows"] = [row(1, [16, 2], 4, 0), row(1.094, [16, 0], 4, 2)]
        strafes(shots, data)
        self.assertEqual(shots[1]["strafe"]["first_tick"], 2)
        self.assertEqual(shots[1]["strafe"]["lateral"], 0)
        for invalid in (row(1.02, [64, 25], 0, 0), row(1.2, [16, 0], 4, 1),
                        row(1.03, [16, 0], 4, 8)):
            data["rows"] = [rows[0], invalid, rows[1]]
            with self.assertRaisesRegex(ValueError, "Unresolved release"):
                strafes(shots, data)

    def test_batched_left_aim_on_right_strafe(self):
        # Both 10-frame pivot commands from PivotR shot 4 reached the game
        # on the launch frame. The first lateral step is six frames later.
        for marker in (104, 112):
            self.assertEqual(release_pivot(("STICK_LEFT 10",), marker), ("STICK_LEFT 3",))
        self.assertEqual(release_pivot(("STICK_RIGHT 10",), 119), ())

    def test_gamepad_pulse_boundaries(self):
        for direction in ("LEFT", "RIGHT"):
            stick = "STICK_"+direction
            self.assertEqual(release_pivot((stick+" 10",), 90), (stick+" 10",))
            self.assertEqual(release_pivot((stick+" 10",), 96), (stick+" 3",))
            self.assertEqual(release_pivot((stick+" 2",), 116), (stick+" 2",))
            self.assertEqual(release_pivot((stick+" 10",), 118), ())
        self.assertEqual(release_pivot((), 114), ())
        self.assertEqual(sha256((Path(__file__).resolve().parents[1]/"tools"/
                                 "greatbow_handoff90.py").read_bytes()).hexdigest(), POLICY)

    def test_window(self):
        self.assertEqual([travel_limit(t) for t in (0, 3, 4, 5, 19, 20)], [0, 0, 16, 32, 256, 256])

    def test_rathian_displacement(self):
        obs = movement([(0, 55091, (1916, -15, 2921)), (5, 55091, (1939, -25, 2996))], -1)
        self.assertEqual(obs["result"], "outside_motion")
        self.assertEqual(obs["opposite"], 75.57)
        self.assertEqual(obs["max_at_opposite"], 32)

    def test_stick_both_sides(self):
        for yaw in (0, 16384, 32768, 49152, 55091, 65535):
            for side, stick in ((1, 32768), (-1, 0)):
                obs = direction([frame(1, 0, yaw), frame(6, side*48, yaw, stick)], side)
                self.assertEqual((obs["result"], obs["matching"], obs["conflicting"]),
                                 ("confirmed", 1, 0))

    def test_opposite_movement_within_limit_stays_flagged(self):
        obs = direction([frame(0, 0), frame(6, 48)], -1)
        self.assertEqual(obs["result"], "opposite")
        self.assertEqual(obs["conflicting"], 0)

    def test_reaction_and_roll_never_count_as_travel(self):
        for act in ((64, 25), (1, 6)):
            obs = direction([frame(1, 0), frame(4, -16), frame(5, 90, action=act), frame(6, 120)], -1)
            self.assertEqual((obs["result"], obs["along"], obs["opposite"]), ("short", 16, 0))

    def test_conflicting_and_inactive_axes(self):
        for angle, strength, conflicts in ((32768, 127, 1), (0, 49, 0), (16384, 127, 0)):
            obs = direction([frame(1, 0), frame(6, -48, stick=angle, strength=strength)], -1)
            self.assertEqual((obs["result"], obs["conflicting"]), ("unverified_input", conflicts))

    def test_reject_bad_heading_and_recorder(self):
        f = frame(4, 16)
        f[8] = 0
        with self.assertRaisesRegex(ValueError, "Quaternion"):
            direction([f], 1)
        with self.assertRaisesRegex(ValueError, "Unexpected field"):
            instrument(b"unknown")
