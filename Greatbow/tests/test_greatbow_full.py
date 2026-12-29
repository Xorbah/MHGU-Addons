"""Full-quest accounting and style input checks using synthetic observations."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from audit_greatbow_full import CELLS, aggregate, check_ammo, outcome, ranged, verify_grid
from greatbow_full_hunt import STYLES, StyleHunter


def row(t, hp, enemy, action=(1, 0), slot=0):
    r = [t, list(action), 0, 0, [], hp, enemy, 600, 5, 5] + [None] * 18
    r[21] = [slot, slot]
    r[26] = [0, 0]
    return r


class FullHunts(unittest.TestCase):
    def test_quest_and_actor_required(self):
        d = dict(rows=[row(0, 100, 800), row(9, 98, 75), row(10, 98, 0)],
                 hp=800, actor="0xab", faints=0, met=0, inputs=[[1, "X"]], end="target_zero")
        death = "[em] 0000ab set action 11:0 param 0\n"
        photo = "[vk] quest photo requested"
        self.assertEqual(outcome(d, death + photo)["hp_end"], 0)
        self.assertEqual(outcome(d, death.replace("11:0", "11:1") + photo)["hp_end"], 0)
        for log in (death, photo, death.replace("11:0", "10:0") + photo, death.replace("ab", "ac") + photo):
            with self.assertRaises(ValueError):
                outcome(d, log)
        d["rows"][-1] = row(10, 0, 0, (256, 0))
        self.assertEqual(outcome(d, death + photo)["faints"], 1)
        d["rows"][1][8] = 4
        with self.assertRaises(ValueError):
            outcome(d, death + photo)

    def test_third_faint_is_a_failure_not_a_timeout(self):
        d = dict(rows=[row(i, hp, 800-i) for i, hp in enumerate([100, 0, 0, 100, 0, 100, 0])],
                 hp=800, faints=3, met=0, inputs=[[1, "X"]], end="third_faint")
        self.assertEqual(outcome(d, "")["faints"], 3)
        d["end"] = "limit"
        with self.assertRaises(ValueError):
            outcome(d, "")

    def test_zero_progress_and_carted_runs_count(self):
        cells = [dict(clear_s=60, net_hp=800,
                      health=dict(hp_start=800, faints=0, hunter_lost=13, seconds=60)),
                 dict(clear_s=None, net_hp=0,
                      health=dict(hp_start=800, faints=3, hunter_lost=300, seconds=180))]
        a = aggregate(cells)
        self.assertEqual((a["hunts"], a["clears"], a["median_clear_s"]), (2, 1, 60))
        self.assertEqual((a["pooled_net_hp_per_min"], a["average_faints"]), (200, 1.5))

    def test_one_volley_two_contacts_no_minion(self):
        log = ("[moves] 100 pl b1 is 0010:005 (3 s)\n"
               "[shotpos] shell a1 at 2 3 4, target 0c, age 1\n"
               "[shotpos] shell a1 at 2 3 4, target ab, age 1\n"
               "[shotpos] shell a2 at 2 3 4, target ab, age 1\n")
        for kind, recoil in ((11, 124), (13, 100)):
            rows = [row(0, 100, 800, slot=1), row(1, 100, 800, (16, 5), 1),
                    row(2, 100, 770, (16, recoil), 1)]
            r = ranged(kind, rows, log, "0xab")
            self.assertEqual([r[k] for k in ("releases", "hit_releases", "contacts",
                                             "preferred_samples")], [1, 1, 2, 1])

    def test_greatbow_uses_launch_counter(self):
        rows = [row(i, 100, 800, slot=74) for i in range(3)]
        rows[1][26] = rows[2][26] = [0, 1]
        self.assertEqual(ranged(26, rows, "", "0xab")["sampled_slots"], {"0": 1})

    def test_coating_and_empty_magazine_checks(self):
        rows = [row(0, 100, 800, slot=74), row(1, 100, 800, (16, 0), 74),
                row(2, 100, 800), row(3, 100, 800, (16, 0))]
        log = "[moves] 100 pl b1 is 0010:000 (3 s)\n" * 2
        with self.assertRaises(ValueError):
            check_ammo(ranged(17, rows, log, "0xab"))
        check_ammo(ranged(17, rows[2:], log, "0xab"))
        with self.assertRaises(ValueError):
            check_ammo(ranged(13, rows, " is 0010:004 " * 4, "0xab"))

    def test_last_coating_consumed_on_release(self):
        rows = [row(0, 100, 800, (16, 2)), row(1, 100, 800, (16, 0)),
                row(2, 100, 800, (16, 2), 74), row(3, 100, 800, (16, 0), 74)]
        rows[1][21] = [74, 0]
        log = "[moves] 100 pl b1 is 0010:000 (3 s)\n" * 2
        ammo = ranged(17, rows, log, "0xab")
        check_ammo(ammo)
        self.assertEqual(ammo["depleted_at"], 1)
        self.assertEqual(ammo["sampled_slots"], {"0": 1, "74": 1})
        rows[1][21] = [0, 0]
        with self.assertRaises(ValueError):
            check_ammo(ranged(17, rows, log, "0xab"))

    def test_each_cell_needs_two_different_recordings(self):
        runs = [dict(kind=k, style=STYLES[s], tag=str((k, s, rep)), policy={})
                for k, s in CELLS for rep in range(2)]
        self.assertEqual(len(runs), 44)
        verify_grid(runs)
        for invalid in (runs[:-1], runs[:-1] + [runs[0]], runs[:-2] + [runs[-1]],
                        runs[:-1] + [dict(runs[-1], policy={"changed": True})]):
            with self.assertRaises(ValueError):
                verify_grid(invalid)

    def test_follow_up_is_pressed_once_per_shot(self):
        for style in range(6):
            hunter = StyleHunter(206, style)
            args = (5, 4, 5, 3, 2, [0]*16, 550, 400)
            self.assertEqual(hunter.technique_input(*args), ("A 5",) if style in (1, 2) else ())
            self.assertFalse(hunter.technique_input(*args))
        with self.assertRaises(ValueError):
            StyleHunter(206, 6)
