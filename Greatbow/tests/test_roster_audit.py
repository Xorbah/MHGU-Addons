"""Guardrails for the offline competitive comparison."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from audit_greatbow_roster import inspect, check_grid, summarize, PRIMARY, QUESTS, NAMES, ROSTER, verify_coating_policy, move_rate
from greatbow_roster_tactics import GUNNERS, Melee, ROUTES


LOG = "[gb-link] callbacks=1\n[gb-pivot] attach=1\nquest_prep quest 807 test\n"


def fixture():
    def row(t, hp, target):
        r = [t, [1, 0], 0, 0, [0] * 4, hp, target, 600, 2, 2, [0] * 6, 0, 0,
             600, [], 0, [], [], [1, t], [], [], [74, 74], 0, [0] * 3]
        return r

    return dict(setup=dict(gear=[26, 1, 3], armor=[1067, 6], ammo=[208, 50],
                           area=2, stage=24, quest=807, policy="cohort-1", duration=90),
                live_armor=[[160 + j, 1067] for j in range(1, 6)],
                worn_slots=[0, 14, 15, 16, 17, 18, 65535], gear=[90, 1], style=0,
                quest=807, species=1, attack=[84, 80], hp=4500, actor="0x1234",
                inputs=[[1, "X 7"]], met=0, end="limit",
                rows=[row(0, 100, 4500), row(30, 0, 4400), row(60, 100, 4450),
                      row(90, 80, 4450), row(96, 0, 4000)])


class RosterTests(unittest.TestCase):
    def test_includes_recovery_and_camp_and_excludes_overtime(self):
        d = fixture()
        d["rows"][1][8] = 0
        h = inspect(d, LOG, False)
        self.assertEqual((h["damage"], h["recovery"], h["net"]), (100, 50, 50))
        self.assertEqual((h["hunter_lost"], h["faints"], h["apart_seconds"]), (120, 1, 30))
        self.assertEqual(h["first_half_loss"], 100)
        self.assertEqual(h["shots"]["hit_releases"], 0)

    def test_wrong_equipment_target_or_rules(self):
        for key, value in (("gear", [26, 1]), ("style", 1), ("live_armor", []),
                           ("species", 7), ("end", "unload"), ("inputs", [])):
            with self.subTest(key=key), self.assertRaises(ValueError):
                inspect(dict(fixture(), **{key: value}), LOG, False)
        with self.assertRaises(ValueError):
            inspect(fixture(), LOG, True)
        for marker in ("[dummy] holding", "[dummy] summoned", "[control] emact"):
            with self.assertRaises(ValueError):
                inspect(fixture(), LOG + marker, False)

    def test_missing_or_short_samples(self):
        for rows in ([], fixture()["rows"][:3], fixture()["rows"][::-1]):
            with self.assertRaises(ValueError):
                inspect(dict(fixture(), rows=rows), LOG, False)
        d = fixture()
        d["rows"][2][6] = 0
        with self.assertRaises(ValueError):
            inspect(d, LOG, False)

    def test_grid_keeps_zeroes_excludes_greatbow_from_peer_median(self):
        grid = [dict(weapon=NAMES[k], quest=q, net=i, damage=i, recovery=0,
                     progress_pct=i, first_half_loss=i, hunter_lost=10, faints=0)
                for q in QUESTS for i, k in enumerate(PRIMARY)]
        totals, comparisons = summarize(grid)
        self.assertEqual(totals[0]["positive"], 0)
        self.assertEqual(comparisons[0]["peers_pct"], 5.5)
        self.assertEqual(comparisons[0]["stock_pct"], 4.5)
        for wrong in (grid[:-1], grid + grid[:1], grid[:-1] + grid[:1]):
            with self.assertRaises(ValueError):
                check_grid(wrong, False)

    def test_extra_rathian_opponents_stay_out_of_five_quest_totals(self):
        grid = [dict(weapon=NAMES[k], quest=q) for k in ROSTER for q in QUESTS
                if k in PRIMARY or q == 807]
        check_grid(grid, False, expanded=True)
        with self.assertRaises(ValueError):
            summarize(grid)
        with self.assertRaises(ValueError):
            check_grid(grid[:-1], False, expanded=True)

    def test_uncoated_control_rejects_attempts_and_coated_shots(self):
        d = dict(fixture(), skip_coating=True)
        verify_coating_policy(d, True)
        with self.assertRaises(ValueError):
            verify_coating_policy(d, False)
        with self.assertRaises(ValueError):
            verify_coating_policy(dict(d, inputs=[[5, "X 9 1", "A 9 1"]]), True)
        d["rows"][1][21][0] = 0
        with self.assertRaises(ValueError):
            verify_coating_policy(d, True)

    def test_move_rate_requires_span(self):
        first = "[moves] 20 pl 0c1 is 0001:000 (100.0 s)\n"
        self.assertIsNone(move_rate(first))
        self.assertEqual(move_rate(first + "[moves] 2420 pl 0c1 is 0010:002 (140.0 s)"), 60)

    def test_all_melee_routes_respect_reactions(self):
        self.assertEqual(set(NAMES) - GUNNERS, set(ROUTES))
        for kind in ROUTES:
            bot = Melee(kind)
            self.assertFalse(bot.choose(1, (64, 26), 60, True, 500, "STICK_UP")[1])
            self.assertIn("X 8 4", bot.choose(2, (1, 0), 60, False, 500, "STICK_UP")[1])
            self.assertTrue(bot.choose(3, (1, 0), 60, True, 500, "STICK_UP")[1])


if __name__ == "__main__":
    unittest.main()
