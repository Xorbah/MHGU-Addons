"""Decision checks for the High Rank field trials."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from greatbow_counter_trial import CounterHunter
from greatbow_high_rank import FieldHunter, Recovery, art_slots, lead_vector


class FieldTests(unittest.TestCase):
    def test_consistent_travel_only(self):
        travel = [(0, 0, 0), (.09, 50, 0), (.18, 100, 0)]
        x, z = lead_vector(0, 800, travel, 0, 90)
        self.assertTrue(0 < x <= 176)
        self.assertEqual(z, 800)
        for history, since, tick in ((travel, .1, 100), (travel, 0, 40),
                                     (travel[:2]+[(.18, 25, 0)], 0, 99),
                                     (travel[:2]+[(.18, 800, 0)], 0, 99)):
            self.assertEqual(lead_vector(0, 800, history, since, tick), (0, 800))

    def test_adept_retries_until_actual_draw(self):
        hunter = FieldHunter(807, 3)
        hunter.observe(1, (2, 2), 0, 0)
        counters = [0]*16
        counters[7] = 1
        def play(now, action):
            return hunter.play(now, action, 500, True, 500, "STICK_UP", 0, 60, 0, counters)[1]
        hunter.technique_input(1, 0, 0, 0, 0, counters, 500, 500)
        self.assertEqual(play(1.1, (1, 174)), ())
        self.assertIn("R 40 9", play(2, (1, 0)))
        self.assertIn("R 40 9", play(2.6, (1, 0)))
        hunter.technique_input(2.8, 1, 1, 1, 0, counters, 500, 500)
        self.assertLess(hunter.counter_until, 0)
        self.assertEqual(hunter.events[-1][1], "replant")

    def test_style_caps_and_recovery(self):
        self.assertEqual([sum(bool(x) for x in art_slots(i)) for i in range(6)], [2, 3, 1, 1, 3, 1])
        hunter = FieldHunter(807, 1)
        hunter.meters = (10, 20, 100, 11, 20, 100)
        self.assertEqual(hunter.art_key(4, 610), "DOWN")
        self.assertEqual(hunter.art_key(4, 900), "RIGHT")
        hunter.meters = (0,)*6
        self.assertIsNone(hunter.art_key(4, 500))
        hunter.observe(0, (2, 2), 0, 0)
        self.assertEqual(hunter.technique_input(1, 4, 3, 1, 1, [0]*16, 450, 550), ("A 6",))
        self.assertEqual(hunter.technique_input(1.1, 4, 6, 1, 1, [0]*16, 450, 550), ())

    def test_healing_requires_actual_recovery(self):
        heal = Recovery()
        def choose(t, drawn):
            return heal.choose(t, 27, (1, 0), drawn, 1080, "STICK_UP", False)
        heal.observe(1, 27, (1, 0))
        self.assertEqual(choose(1, True)[1], ("Y 7",))
        self.assertEqual(choose(3, False)[1], ("Y 8",))
        heal.observe(4, 13, (64, 2))
        self.assertEqual(heal.used, 0)
        self.assertIsNone(choose(5, False))
        self.assertEqual(choose(7, False)[1], ("Y 8",))
        heal.observe(9, 63, (1, 85))
        self.assertEqual(heal.used, 1)
        self.assertIsNone(choose(9, False))

    def test_heal_cannot_starve_attack_selection(self):
        h = Recovery()
        h.observe(1, 18, (1, 0))
        self.assertIsNone(h.choose(12, 18, (1, 0), True, 1080, "STICK_UP", False))
        hunter = FieldHunter(1002, 0)
        for t in (10., 10.12, 10.24, 10.36):
            hunter.observe(t, (2, 3), 0, 0)
        _, cmd = hunter.play(10.36, (1, 0), 700, True, 490, "STICK_UP", 0, 18, 0, [0]*16)
        self.assertIn("R 45 10", cmd)
        self.assertEqual(hunter.events[-1][1], "low health opening")

    def test_repeated_turn_checks_do_not_use_attack_table(self):
        for quest, motion in ((1006, (2, 3)), (1002, (2, 3)), (807, (1, 3))):
            h = FieldHunter(quest, 1)
            for t in (1., 1.12, 1.24, 1.36):
                h.observe(t, motion, 0, 0)
            for _ in range(3):
                self.assertEqual(h.opening(1.36), "settled turn")
            h.used = h.since
            self.assertIsNone(h.opening(1.36))

    def test_counter_extends_only_the_evade_opportunity(self):
        h = CounterHunter(1006, 3)
        h.observe(3, (2, 0), 100, 0)
        cues = [0]*16
        cues[7] = 1
        h.technique_input(3, 0, 0, 0, 0, cues, 600, 920)
        def viable(t, action, dist):
            return h.prioritize(t, action, True, dist, 0, 45, 600)
        self.assertFalse(viable(4, (1, 174), 1350))
        self.assertTrue(viable(5.85, (1, 0), 2182))
        self.assertFalse(viable(5.85, (1, 0), 2410))
        self.assertFalse(viable(7, (1, 0), 1560))
        h.technique_input(6, 1, 2, 1, 0, cues, 600, 2100)
        self.assertFalse(viable(6.1, (1, 0), 2050))


class FieldEvidence(unittest.TestCase):
    def test_grid_counts_even_failures(self):
        from audit_greatbow_high_rank import roster, verify_grid
        runs = [dict(quest=q, kind=k, style=s, policy=m, controller="fixture", tag=str(i))
                for i, (q, k, s, m) in enumerate(roster())]
        self.assertEqual(len(runs), 75)
        verify_grid(runs)
        for broken in (runs[:-1], runs[:-1]+[runs[0]], runs[:-1]+[dict(runs[-1], controller="other")]):
            with self.assertRaises(ValueError):
                verify_grid(broken)

    def test_power_two_is_a_coating_not_a_bowgun_stack(self):
        from audit_greatbow_full import ranged
        rows = [[None]*22 for _ in range(2)]
        rows[0][1], rows[1][1] = [16, 2], [16, 0]
        rows[0][21], rows[1][21] = [1, 1], [74, 1]
        ammo = ranged(17, rows, "", "0xab", power_slot=1)
        self.assertEqual((ammo["preferred_samples"], ammo["depleted_at"]), (1, 1))
        self.assertEqual(ranged(17, rows, "", "0xab")["preferred_samples"], 0)
