"""Diablos prediction, obstruction and verification checks without a game process."""
from pathlib import Path
import struct
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from audit_greatbow_sight import digging, edge_check, forecast_results, replay_pose
from greatbow_cue import START
from greatbow_guild_recorder import guild_recorder
from greatbow_sight import SightHunter, joint_positions, obstruction, visible_target
from greatbow_sight_recorder import instrument

HUNTER = (0, 0, 0)
ROOT = (0, 0, 1000)


def hunter(previous=(2, 7), attack=(7, 8), age=3.8):
    h = SightHunter(1002)
    h.observe(0, previous, 0, 1000)
    for i in range(round(age*20)+1):
        h.observe(.05+i/20, attack, 0, 1000)
    h.face(0, 1000, 0)
    return h


def play(h):
    return h.play(h.history[-1][0], (1, 0), 1000, True, 600, "STICK_UP", 0, 100, 0, [0]*16)[1]


class PredictionTests(unittest.TestCase):
    def test_pass_only_on_late_known_chain(self):
        h = hunter()
        self.assertNotIn(START, play(h))
        self.assertNotIn(START, play(h))
        self.assertEqual([e[1] for e in h.events], ["burrow risk"])
        self.assertIn(START, play(hunter(age=3.2)))
        self.assertIn(START, play(hunter(previous=(7, 5))))
        self.assertIn(START, play(hunter(attack=(7, 4))))

    def test_do_not_reuse_chain_or_suppress_surfacing(self):
        h = hunter()
        play(h)
        h.observe(4, (6, 0), 0, 1000)
        h.below = True
        self.assertNotIn(START, play(h))
        h.below = False
        for i in range(34):
            h.observe(4.1+i/20, (7, 15), 0, 1000)
        self.assertIn(START, play(h))
        h.observe(6, (7, 15), 0, 1000, False)
        self.assertIsNone(h.rush_chain)
        self.assertIsNone(h.bearing)

    def test_only_one_preplant_sidestep(self):
        h = hunter(attack=(7, 4))
        h.pose(ROOT, 0, {142: (0, 190, 1100), 15: (0, 200, 870)})
        self.assertEqual(play(h), ("STICK_LEFT 11",))
        h.pose(ROOT, 0, {142: (0, 190, 1100), 15: (0, 200, 870)})
        self.assertIn(START, play(h))
        self.assertEqual(sum(e[1] == "seek lane" for e in h.events), 1)

    def test_no_prediction_credit_after_zone_change(self):
        def sample(t, area, motion):
            b = [None]*19
            b[0], b[5], b[8], b[9], b[10], b[18] = t, 100, 7, area, [0]*6, motion
            return b
        cue = [[1, "burrow risk", 1100]]
        rows = [sample(1+i/10, 7, [7, 8]) for i in range(51)]
        self.assertEqual(forecast_results(rows, cue)[0]["observed"], "no_dig")
        rows[3] = sample(1.3, 7, [6, 0])
        self.assertEqual(forecast_results(rows, cue)[0]["observed"], "dig")
        rows[2][9] = 2
        self.assertEqual(forecast_results(rows, cue)[0]["observed"], "unknown")
        self.assertFalse(digging([7, 15], 30))


class VisibilityTests(unittest.TestCase):
    def test_legs_torso_head_and_club_occlude_only_in_front(self):
        for bone in (15, 17, 19, 21, 80, 90, 1, 2, 3, 101, 103, 145):
            with self.subTest(bone=bone):
                tail = (0, 200, 1100)
                self.assertEqual(obstruction(HUNTER, tail, 142, {bone: (0, 180, 850)}), bone)
                self.assertIsNone(obstruction(HUNTER, tail, 142, {bone: (0, 180, 1300)}))
                self.assertIsNone(obstruction(HUNTER, tail, 142, {bone: (0, 600, 850)}))

    def test_mid_leg_and_alternate_wing(self):
        pts = {15: (0, 340, 810), 17: (0, 40, 810), 141: (0, 190, 1040), 8: (255, 240, 940)}
        target, blocked = visible_target(HUNTER, ROOT, pts, 141)
        self.assertEqual(target[0], 8)
        self.assertIn(141, blocked)
        self.assertEqual(visible_target(HUNTER, ROOT, {141: pts[141], 145: (0, 180, 1150)})[0][0], 141)

    def test_no_club_target_or_forced_aim(self):
        self.assertIsNone(visible_target(HUNTER, ROOT, {145: (0, 170, 1050)})[0])
        h = hunter()
        h.pose(ROOT, 0, {142: (0, 190, 1100), 15: (0, 200, 870)})
        self.assertEqual(h.aim(0, 1000, 0, 95), ())
        self.assertIsNone(h.target)
        self.assertTrue(h.lanes[-1][-1])

    def test_read_extra_bones_and_skip_missing_or_invalid_ids(self):
        ids = bytearray([255]*146)
        ids[145], ids[17] = 0, 1
        poses = bytearray(320)
        struct.pack_into("<3f", poses, 64, 0, 190, 1000)
        struct.pack_into("<3f", poses, 224, 0, 80, 950)
        self.assertEqual(set(joint_positions(2, ids, poses, ROOT)), {145, 17})
        self.assertFalse(joint_positions(2, ids[:145], poses, ROOT))
        self.assertFalse(joint_positions(2, ids, poses[:-1], ROOT))

    def test_edge_replay_keeps_range_and_rejects_stale_poses(self):
        points = {142: (95, 190, 1100), 15: (0, 190, 900)}
        result = edge_check(HUNTER, ROOT, points)
        self.assertIsNone(result["choice"])
        self.assertEqual(result["alternative"], [142, 35])
        self.assertIsNone(edge_check(HUNTER, (0, 0, 300), points)["alternative"])
        pose = [4, 1, 2, 2, ROOT, points]
        self.assertIsNone(replay_pose({"draw": 1, "at": 4.5}, [pose], []))

    def test_scope_and_recorder_hash(self):
        with self.assertRaisesRegex(ValueError, "only available"):
            guild_recorder(".", 807, arm="Sight")
        with self.assertRaisesRegex(ValueError, "Unexpected exit"):
            instrument(b"other")
