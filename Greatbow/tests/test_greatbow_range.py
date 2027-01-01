"""Gamepad-only range trial regression checks."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from audit_greatbow_range import attach_plans, compare_ranges, movement_windows
from greatbow_cue import START
from greatbow_guild_recorder import guild_recorder
from greatbow_range import RangeHunter, candidate, expected_shift, project_joints
from greatbow_range_recorder import instrument

ROOT = (0, 0, 1000)


def sample(h, index):
    now = index/40
    h.observe(now, (7, 4) if index else (2, 3), 0, 825)
    h.pose((0, 0, 825), 0, {1: (0, 190, 825), 103: (0, 200, 525)})
    h.face(0, 825, 0)


def play(h, now, stamina=600):
    return h.play(now, (1, 0), 825, True, stamina, "STICK_UP", 0, 100, 0, [0]*16)[1]


class RangeTests(unittest.TestCase):
    def test_direction_depends_on_pose_and_motion(self):
        head = {103: (300, 120, 1000)}
        self.assertEqual(expected_shift((7, 4), ROOT, head), (175, 0))
        self.assertEqual(expected_shift((7, 2), ROOT, head), (-240, 0))
        self.assertEqual(expected_shift((7, 15), ROOT, {}), (0, 0))
        self.assertEqual(expected_shift((2, 7), ROOT, head), (0, 0))

    def test_one_step_then_start_normal_hold(self):
        h = RangeHunter(1002)
        for i in range(95):
            sample(h, i)
        self.assertEqual(play(h, 2.35), ("STICK_DOWNLEFT 14",))
        for i in range(95, 113):
            sample(h, i)
        self.assertEqual(play(h, 2.8), ("STICK_UP 13", START))
        self.assertEqual(h.plans[0][2:4], [825, 650])
        self.assertFalse(h.preparing(2.8))
        self.assertEqual(len([e for e in h.events if e[1] == "range input"]), 1)

    def test_no_position_plan_while_unsafe_or_without_stamina(self):
        h = RangeHunter(1002)
        for i in range(95):
            sample(h, i)
        play(h, 2.35, 180)
        h.below = True
        play(h, 2.35)
        self.assertIsNone(h.adjusted)
        h.observe(2.4, (6, 0), 0, 825, False)
        self.assertFalse(h.samples)
        self.assertIsNone(h.bearing)
        self.assertFalse(h.preparing(2.4))

    def test_translation_is_not_counted_twice(self):
        def poses(moves):
            return [(i/10, (100*i, 0, 1000), {142: (100*i+x, 170, 1000)})
                    for i, x in enumerate(moves)]
        for moves in ((0, 0, 0), (0, 30, 0), (0, 200, 400)):
            self.assertEqual(project_joints(poses(moves), 110, 1000)[1], {})
        points = poses([0, 40, 80])
        self.assertFalse(project_joints(points, 30, 1000)[1])
        projected, shifts = project_joints(points, 110, 1000)
        self.assertEqual(shifts[142], (105, 0))
        self.assertEqual(projected[142][0], 385)
        self.assertEqual(points[-1][2][142][0], 280)

    def test_pivot_budget_and_foreground_leg(self):
        parts = {142: (230, 200, 980), 1: (0, 180, 1000)}
        self.assertEqual(candidate(0, 1000, ROOT, 0, parts, None, 0, 80)[0], 142)
        self.assertEqual(candidate(0, 1000, ROOT, 0, parts, None, 0, 119)[0], 1)
        parts[15] = (195, 190, 830)
        self.assertEqual(candidate(0, 1000, ROOT, 0, parts, None)[0], 1)
        self.assertIsNone(candidate(0, 1000, ROOT, 0, {145: (0, 180, 980)}, None))

    def test_aim_emits_only_pivot_and_loses_stale_motion(self):
        h = RangeHunter(1002)
        for i in range(3):
            h.observe(i/10, (7, 4), 0, 1000)
            h.pose(ROOT, 0, {142: (60+i*10, 190, 970)})
        self.assertEqual(h.aim(0, 1000, 0, 105), ("STICK_LEFT 10",))
        self.assertGreater(h.forecasts[-1][3][0], 0)
        h.observe(.25, (7, 2), 0, 1000)
        self.assertFalse(h.samples)
        h.below = True
        self.assertEqual(h.aim(0, 1000, 0, 110), ())

    def test_compare_only_matched_releases(self):
        shot = dict(draw=2, at=9, distance=1260, hit=True, last_aim="tail")
        run = dict(arm="Range", plants=[dict(draw=2, at=4, decision=[3.8, "recovery input",
                   [7, 4], 3.1, 1000])], exit_samples=[shot])
        data = dict(events=[], plans=[[3.8, [7, 4], 1000, 1175, 142, False]],
                    aim_log=[[2, 100, 142, 45, 0]], forecasts=[[2, 100, 142, [13, 0], 8]])
        attach_plans(run, data)
        result = compare_ranges([run])
        self.assertEqual((result["led_hits"], result["retained"], result["better"]), (1, 1, 1))
        self.assertEqual(result["expected_mae"], 85)
        data["forecasts"][0][0] = 1
        with self.assertRaisesRegex(ValueError, "Inconsistent forecast"):
            attach_plans(run, data)

    def test_steps_match_only_the_current_opening(self):
        rows = [[t, None, 0, 0, [0], 100, 0, 0, 7, 7, [x, 0, 0]]
                for t, x in [(1, 0), (1.2, 70), (5, 100), (5.2, 100)]]
        inputs = [[t, "range input", [7, 4], 800, 850, 3, "STICK_DOWNLEFT"] for t in (1, 5)]
        plants = [dict(draw=1, decision=[6, "recovery input", [7, 4], 2.9])]
        moves = movement_windows(rows, inputs, plants)
        self.assertEqual([m["draw"] for m in moves], [None, 1])
        self.assertEqual([m["displacement"] for m in moves], [70, 0])

    def test_recorder_scope(self):
        with self.assertRaisesRegex(ValueError, "only available"):
            guild_recorder(".", 807, arm="Range")
        with self.assertRaisesRegex(ValueError, "Unexpected source"):
            instrument(b"unverified")


if __name__ == "__main__":
    unittest.main()
