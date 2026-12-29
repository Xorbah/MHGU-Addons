"""Check the Guild High Rank aggregation with small timelines."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from audit_greatbow_precision import aggregate, identity, low_plants, summarize_grid, release_types, punish_results


def state(draw, shot, hp, phase=1):
    return [None, None, phase, None, [draw, shot], hp]


class PrecisionAuditTests(unittest.TestCase):
    def test_distinguish_same_damage_previous_controller(self):
        self.assertEqual(identity("great_26_3_NewFieldPrecisionLegacyA0-807-1"),
                         ("previous_ai", 807, "A"))
        self.assertEqual(identity("great_26_3_NewFieldPrecisionCueC0-1006-1"),
                         ("revised", 1006, "C"))
        self.assertEqual(identity("gs_7_7_NewFieldControlD0-1006-1"),
                         ("gs", 1006, "D"))
        with self.assertRaises(ValueError):
            identity("bow_17_7_NewFieldPrecisionA0-807-1")

    def test_plant_health_precedes_impact(self):
        rows = [state(1, 0, 50), state(1, 0, 10, 2), state(1, 1, 10, 4),
                state(2, 1, 25), state(2, 2, 25, 4), state(2, 2, 25, 4),
                state(3, 2, 24), state(3, 2, 0, 0), state(4, 2, 35)]
        self.assertEqual(low_plants(rows, 35), dict(plants=2, released=1))
        self.assertEqual(low_plants(rows, 85), dict(plants=4, released=2))

    def test_art_and_late_strain_are_not_precision(self):
        def frame(draw, shot, phase, ticks, art):
            row = state(draw, shot, 100, phase) + [None]*26
            row[3] = ticks
            row[29] = [0, 0, art, 0, 0, art]
            row[31] = [175, 32, 0] if phase == 4 else None
            return row
        rows = [frame(1, 0, 3, 2, 0), frame(1, 1, 4, 0, 0), frame(1, 1, 4, 2, 0),
                frame(2, 1, 3, 62, 0), frame(2, 2, 4, 0, 0), frame(3, 3, 4, 0, 1)]
        self.assertEqual(release_types(rows, 175), dict(ordinary=2, art_samples=1, precision=1))

    def test_prioritized_draw_cannot_claim_a_later_release(self):
        one, two = state(1, 0, 34), state(2, 1, 78, 4)
        one[0], two[0] = 6.3, 15.
        d = dict(rows=[one, two], events=[[6., "low HP punish", 34, "knockdown"]])
        self.assertTrue(punish_results(d)[0]["planted"])
        self.assertFalse(punish_results(d)[0]["fired"])

    def test_partial_trials_cannot_replace_complete_grid(self):
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            summarize_grid([dict(tag="1", quest=807, arm="revised")])
        with self.assertRaisesRegex(ValueError, "Reused"):
            summarize_grid([dict(tag="1"), dict(tag="1")])

    def test_failed_hunts_and_recovery_remain_in_rate(self):
        def case(elapsed, net, same):
            return dict(kind=7, health=dict(seconds=elapsed, faints=3, damage=net+20,
                        hp_start=4500, hunter_lost=420), outcome="third_faint", net_hp=net,
                        low_hp_in_area_s=10, confirmed_drinks=1, ammo=None,
                        together=dict(seconds=same, net=net), first_90=dict(complete=False))
        g = aggregate([case(120, 160, 90), case(60, 20, 30)])
        self.assertEqual((g["net_per_min"], g["same_area_per_min"]), (60, 90))
        self.assertEqual((g["faints"], g["clear_s"], g["under_35_pct"]), (6, [], 16.7))
        self.assertIsNone(g["opening_90_median"])


if __name__ == "__main__":
    unittest.main()
