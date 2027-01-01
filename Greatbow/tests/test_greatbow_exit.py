"""Diablos post-release, posed-joint and audit checks without the game."""
from pathlib import Path
import struct
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from audit_greatbow_exit import part_counter, pending_part, trace
from greatbow_exit import ExitHunter, joint_positions, select_target
from greatbow_exit_recorder import instrument, part_observer
from greatbow_guild_recorder import guild_recorder

ORIGIN = (0, 0, 1000)


class ExitTests(unittest.TestCase):
    def test_remap_and_invalid_joint_data(self):
        ids = bytearray([255]*145)
        ids[8], ids[142], ids[1] = 2, 0, 1
        poses = bytearray(480)
        struct.pack_into("<3f", poses, 64, 200, 170, 1000)
        struct.pack_into("<3f", poses, 224, float("nan"), 0, 0)
        struct.pack_into("<3f", poses, 384, -200, 250, 930)
        self.assertEqual(joint_positions(3, ids, poses, ORIGIN),
                         {142: (200, 170, 1000), 8: (-200, 250, 930)})
        self.assertFalse(joint_positions(3, ids, poses[:470], ORIGIN))
        self.assertFalse(joint_positions(3, ids[:140], poses, ORIGIN))

    def test_shaft_before_wing_but_never_club_or_occluded_shaft(self):
        pts = {145: (5, 190, 800), 8: (-200, 255, 950), 142: (180, 185, 950)}
        def target():
            return select_target(0, 1000, 0, pts, ORIGIN)
        self.assertEqual(target()[0], 142)
        pts[142] = (50, 185, 1190)
        self.assertEqual(target()[0], 8)
        pts[142] = (50, 600, 900)
        self.assertEqual(target()[0], 8)
        del pts[8]
        self.assertIsNone(target())

    def test_recoil_once_only_after_launch(self):
        h = ExitHunter(1002)
        h.observe(1, (7, 4), 0, 1000)
        def step(phase, tick=3, shots=1, stamina=300):
            return h.after_shot(1, phase, tick, shots, (16, 0), 2100, stamina, 0, 2100)
        for phase in range(4):
            self.assertFalse(step(phase))
        self.assertFalse(step(4, shots=0))
        self.assertFalse(step(4, tick=0))
        self.assertEqual(step(4), ("B 5",))
        self.assertFalse(step(4))
        self.assertFalse(step(4, shots=2, stamina=149))
        self.assertFalse(step(4, shots=3, tick=18))

    def test_roll_and_reposition_end_on_next_plant(self):
        h = ExitHunter(1002)
        h.observe(1, (7, 4), 0, 1000)
        h.pose(ORIGIN, 0, {103: (300, 80, 980)})
        h.after_shot(1, 4, 5, 1, (16, 0), 1000, 450, 0, 1000)
        def act(t):
            return h.play(t, (1, 0), 990, True, 450, "STICK_UP", 0, 100, 0, [0]*16)[1]
        self.assertEqual(act(1.5), ("STICK_RIGHT 19", "B 6 2"))
        self.assertEqual(act(2.2), ("STICK_RIGHT 10",))
        h.after_shot(2.3, 1, 1, 1, (16, 2), 990, 450, 0, 990)
        self.assertLess(h.exit_until, 0)

    def test_lost_target_clears_aim_and_exit(self):
        h = ExitHunter(1002)
        h.observe(1, (7, 4), 0, 1000)
        h.pose(ORIGIN, 0, {141: (220, 190, 950)})
        self.assertIn("LEFT", h.aim(0, 1000, 0, 95)[0])
        h.observe(2, (7, 4), 0, 1000, False)
        self.assertIsNone(h.target)
        self.assertFalse(h.aim(0, 1000, 0, 96))

    def test_exit_mode_is_specific_to_diablos(self):
        with self.assertRaisesRegex(ValueError, "only available"):
            guild_recorder(".", 807, arm="Exit")
        with self.assertRaisesRegex(ValueError, "Unexpected exit"):
            part_observer(b"unverified")

    def test_unknown_capture_loop_fails_closed(self):
        with self.assertRaisesRegex(ValueError, "Unexpected source"):
            instrument(b"unexpected")


def row(t, shots, hp, part=None, enemy=1000):
    r = [None]*34
    r[0], r[4], r[5], r[6] = t, [1, shots, int(enemy < 1000)], hp, enemy
    r[10], r[14], r[18] = [0, 0, 0, 0, 0, 1000], [0]*16, [7, 4]
    r[33] = part or [0]*8
    return r


class AuditTests(unittest.TestCase):
    def test_exact_counter_only(self):
        a, b = row(0, 0, 100), row(.1, 1, 100)
        b[33][7] = 120
        self.assertEqual(part_counter(a, b, 120), 7)
        self.assertIsNone(part_counter(b, b, 120))
        b[33][2] = 120
        self.assertIsNone(part_counter(a, b, 120))

    def test_transient_part_must_match_contact_and_hp_drop(self):
        stream = [[100, 4, 2, 800, [0]*8], [100.25, 4, 3, 800, [0]*7+[145]],
                  [100.28, 4, 3, 655, [0]*8]]
        self.assertEqual(pending_part(stream, 4, 145), 7)
        self.assertIsNone(pending_part(stream, 3, 145))
        self.assertIsNone(pending_part(stream, 4, 96))
        stream[-1][0] += 1
        self.assertIsNone(pending_part(stream, 4, 145))

    def test_same_window_regardless_of_recovery_length(self):
        rows = [row(0, 0, 100), row(.1, 1, 100), row(.3, 1, 100, [0, 55]+[0]*6, 945),
                row(1.9, 1, 62, enemy=945), row(2.1, 1, 62, enemy=945),
                row(2.2, 1, 0, enemy=945)]
        r, = trace(rows, [1], [], [[1, 99, 142, 0, 0]])
        self.assertTrue(r["complete"] and r["heavy"])
        self.assertEqual((r["lost"], r["part"], r["last_aim"]), (38, 1, "tail"))
        self.assertFalse(trace(rows[:3], [1], [], [])[0]["complete"])
