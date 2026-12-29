"""Regression tests for the offline Greatbow hunt reader."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from audit_greatbow_hunts import analyze, engagement, field_actions, planted_pose, projectiles, validate_match, validate_repeats
from greatbow_field_tactics import Tactics, pivot, steer


def sample(t, hp, target, area=5, phase=0, counts=(0, 0), action=1):
    return [t, [action, 2], phase, 0, list(counts) + [0, 0], hp, target,
            600, area, 5, [10, 0, 20, 400, 0, 0], 0, 1]


def run_data():
    return dict(tag="test", quest=206, species=85, gear=[26, 1], style=0,
                attack=[50, 80], hp=120, actor="0xabc", end="target_zero",
                rows=[sample(0, 100, 120, area=0), sample(4, 100, 120),
                      sample(5, 100, 120, phase=2, counts=(1, 0), action=16),
                      sample(9.8, 100, 60, phase=4, counts=(1, 1)),
                      sample(12, 0, 60, counts=(1, 1)),
                      sample(24, 100, 70, area=0, counts=(1, 1)),
                      sample(64, 71, 70, counts=(1, 1)),
                      sample(70, 100, 0, counts=(1, 1))])


LOG = "quest_prep quest 206 (obj 206) id=1\n"


class HuntAudit(unittest.TestCase):
    def test_recovery_and_respawn(self):
        result = analyze(run_data(), LOG)
        self.assertEqual(result["kill_s"], 66)
        self.assertEqual(result["approach_s"], 4)
        self.assertEqual(result["first_faint_s"], 8)
        self.assertEqual(result["total"]["damage"], 130)
        self.assertEqual(result["total"]["recovery"], 10)
        self.assertEqual(result["total"]["faints"], 1)
        self.assertEqual(result["total"]["large_heals"], 1)
        self.assertEqual(result["total"]["apart_seconds"], 40)
        self.assertEqual(result["first_60s"]["damage"], 60)
        self.assertNotIn("first_180s", result)
        self.assertEqual(result["plants"]["median_draw_s"], 4.8)

    def test_controller_range(self):
        rows = [sample(0, 100, 120, area=0), sample(1, 100, 120),
                sample(3, 100, 120, action=64), sample(4, 0, 120),
                sample(6, 100, 120), sample(8, 100, 120)]
        rows[4][10][3] = 900
        bow = engagement(rows, 17)
        self.assertEqual(bow["in_range_s"], 3)
        self.assertEqual(bow["reacting_in_range_s"], 1)
        self.assertEqual(bow["drawn_in_range_s"], 2)
        self.assertEqual(engagement(rows, 26)["in_range_s"], 5)

    def test_coating_and_clip(self):
        hunter = Tactics(17)
        args = ((1, 0), (0, 0), 0, 460, True)
        self.assertEqual(hunter.choose(0, *args, 74, 500, "STICK_UP", 0)[1], ("X 9 1", "A 9 1"))
        hunter.observe((16, 15), 0)
        self.assertIn("R 66 12", hunter.choose(4, *args, 0, 500, "STICK_UP", 0)[1])
        gun = Tactics(11)
        gun.observe((16, 1), 1)
        gun.observe((64, 4), 1)
        gun.observe((1, 0), 1)
        self.assertEqual(gun.shots, 0)
        for act in ((16, 1), (1, 0), (16, 5), (16, 5)):
            gun.observe(act, 1)
        self.assertEqual(gun.shots, 4)

    def test_steer_across_wrap_and_evade(self):
        self.assertEqual(steer(0, 1, 359), ("STICK_UP", 1))
        self.assertEqual(pivot(0, 1, 65535), ())
        self.assertEqual(pivot(1, 0, 0), ("STICK_LEFT 10",))
        self.assertEqual(pivot(-1, 0, 0), ("STICK_RIGHT 10",))
        hunter = Tactics(17)
        args = ((1, 0), (0, 0), 0, 150, True, 0, 500, "STICK_UP", 0)
        self.assertIn("B 7 3", hunter.choose(1, *args)[1])
        self.assertNotIn("B 7 3", hunter.choose(2, *args)[1])

    def test_field_traces(self):
        run = run_data()
        run["setup"] = dict(policy="field-1")
        with self.assertRaisesRegex(ValueError, "pivot hooks"):
            analyze(run, LOG)
        rows = run["rows"][2:4]
        for row in rows:
            row.extend([0] * (21 - len(row)) + [[0, 0], 65534, [0, 1, 2]])
        rows.insert(1, rows[0].copy())
        rows[1][22] = 2
        rows[2][1] = [16, 0]
        rows[2][21] = [74, 74]
        fields = field_actions(rows, 26)
        self.assertEqual(fields["power_lv1_or_normal_lv2"], 1)
        self.assertEqual(fields["max_stake_axis_drift_cm"], 0)
        self.assertEqual(fields["max_sweep_degrees"], .022)

    def test_post_clear_shot(self):
        release = "[moves] 5 pl 01 is 0010:000 (1 s)\n"
        log = LOG + release + "[vk] quest photo requested (frame 7)\n" + release
        report = analyze(run_data(), log)
        self.assertEqual(report["projectiles"]["release_actions"], 1)
        self.assertTrue(report["release_count_agrees"])

    def test_interruption_and_pivot(self):
        lines = [
            "[gb-pose] 2 62 0 0 120 1 2 3 4 5 6 7 8 9 7 8 9",
            "[gb-pose] 2 0 0 0 65535 10 20 30 40 50 60 70 80 90 70 80 90",
            "[gb-pose] 4 0 1 1 1 10 20 30 40 50 60 70 80 90 70 80 90",
        ]
        self.assertEqual(planted_pose("\n".join(lines)),
                         [dict(shot=1, boots_cm=0, tip_cm=0, turn_deg=.011)])
        with self.assertRaisesRegex(ValueError, "Unpaired"):
            planted_pose("\n".join(lines).replace("4 0 1 1", "4 0 2 1"))

    def test_brief_heavy_launch(self):
        actions = (0, 5, 124, 124, 0, 124)
        rows = [sample(i, 100, 120) for i in range(len(actions))]
        for row, action in zip(rows, actions):
            row[1] = [16, action]
            row.extend([0] * (21 - len(row)) + [[1, 1]])
        self.assertEqual(field_actions(rows, 11)["loaded_slots"], {"1": 2})

    def test_sleeping_target_below_ridge(self):
        hunter = Tactics(26)
        args = ((1, 0), (1, 3), 3)
        self.assertEqual(hunter.choose(10, *args, 850, True, 0, 600, "STICK_UP", 0)[1],
                         ("STICK_UP 16",))
        self.assertIn("A 8 9", hunter.choose(15, *args, 260, True, 0, 600, "STICK_UP", 0)[1])

    def test_repeated_verification(self):
        def clear(tag, weapon):
            return dict(tag=tag, weapon=weapon, quest=206, species=85, setup={}, attack=140,
                        affinity=80, start_hunter_hp=100, outcome="target_zero",
                        projectiles=dict(hit_releases=1, unattributed_contacts=0),
                        release_count_agrees=True, plants=dict(timed_releases=1, releases=1),
                        field=dict(quest_photo=True, target_death=True, controller_sha256="a", sampled_releases=1,
                                   samples_match_log=True, power_lv1_or_normal_lv2=1,
                                   poses=[dict(shot=1)], max_sweep_degrees=15))
        group = [clear(str(i) + name, name) for name in ("Greatbow", "Bow", "Heavy Bowgun")
                 for i in range(2)]
        validate_repeats(group)
        with self.assertRaises(ValueError):
            validate_repeats(group[:3])
        with self.assertRaises(ValueError):
            validate_repeats(group + group)
        group[0]["field"]["controller_sha256"] = "b"
        with self.assertRaisesRegex(ValueError, "Controller"):
            validate_repeats(group)
        group[0]["field"]["quest_photo"] = False
        with self.assertRaisesRegex(ValueError, "Unconfirmed"):
            validate_repeats(group)

    def test_contact_window_excludes_unrelated_damage(self):
        run = run_data()
        for row in run["rows"][3:]:
            row[4][2] = 1
        report = analyze(run, LOG)
        self.assertEqual(report["plants"]["contact_window_drops"], [60])
        self.assertEqual(report["total"]["damage"], 130)

    def test_multihit_and_off_target(self):
        log = ("[moves] 3 pl 01 is 0010:000 (1 s)\n"
               "[shotpos] shell 01 at 0, target 00000abc, age 1\n"
               "[shotpos] shell 01 at 2, target 00000abc, age 2\n"
               "[moves] 8 pl 01 is 0010:000 (2 s)\n"
               "[shotpos] shell 02 at 4, target 00000def, age 1\n")
        result = projectiles(log, 17, "0xabc")
        self.assertEqual((result["release_actions"], result["hit_releases"], result["contacts"]),
                         (2, 1, 2))

    def test_unfinished_draw_and_no_false_kill(self):
        run = run_data()
        run["end"] = "limit"
        run["rows"][-1] = sample(70, 71, 70, phase=2, counts=(2, 1), action=16)
        result = analyze(run, LOG)
        self.assertIsNone(result["kill_s"])
        self.assertEqual(result["plants"]["unresolved"], 1)
        self.assertEqual(result["plants"]["reaction_interruptions"], 0)

    def test_live_armor_gate(self):
        runs = [run_data() for _ in range(3)]
        for run, kind in zip(runs, (26, 17, 11)):
            run.update(gear=[kind, 1], setup=dict(gear=[kind, 1, 1], quest=206, stage=1,
                                                area=5, armor=[1, 1], duration=3100),
                       worn_slots=[0, 14, 15, 16, 17, 18, 65535],
                       live_armor=[[part, 1] for part in range(1, 6)])
        for run in runs:
            run["rows"][0][8] = 5
        validate_match(runs)
        runs[2]["end"] = "manual cutoff"
        with self.assertRaisesRegex(ValueError, "Manually stopped"):
            validate_match(runs)
        runs[2]["end"] = "target_zero"
        runs[2]["rows"][0][8] = 2
        with self.assertRaisesRegex(ValueError, "starting area"):
            validate_match(runs)
        runs[2]["rows"][0][8] = 5
        runs[2]["worn_slots"][1] = 15
        with self.assertRaisesRegex(ValueError, "armor"):
            validate_match(runs)
        runs[2]["worn_slots"][1] = 14
        runs[0]["species"] = 1
        with self.assertRaises(ValueError):
            validate_match(runs)
        runs[0]["species"] = 85
        runs[1]["worn_slots"][2] = 65535
        runs[1]["live_armor"][1] = [2, 0]
        with self.assertRaises(ValueError):
            validate_match(runs)
        with self.assertRaises(ValueError):
            validate_match(runs[:2])

    def test_reject_false_positives(self):
        for bad in ("[dummy] holding", "[dummy] summoned", "[control] emact"):
            with self.assertRaises(ValueError):
                analyze(run_data(), LOG + bad)
        for reason in ("unload", "error", "third_faint", "approach"):
            with self.assertRaises(ValueError):
                analyze(dict(run_data(), end=reason), LOG)
        with self.assertRaises(ValueError):
            analyze(run_data(), "quest_prep quest 2060 (obj 2060)")
        run = run_data()
        run["rows"][-2][8] = 0
        with self.assertRaises(ValueError):
            analyze(run, LOG)


if __name__ == "__main__":
    unittest.main()
