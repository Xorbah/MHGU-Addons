"""Regressions for the prepared hunter. No live process required."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from greatbow_prepared import PreparedHunter, PreparedRecovery, loadout
from greatbow_roster_tactics import NAMES


class PreparedDecisions(unittest.TestCase):
    def test_legal_loadouts(self):
        for k in NAMES:
            if k != 26:
                self.assertEqual(loadout(k, 0), (2, 1, 0))
        self.assertEqual(loadout(26, 2), (76, 0, 0))
        self.assertEqual(loadout(26, 4), (76, 79, 73))
        with self.assertRaises(ValueError):
            loadout(17, 2)

    def test_heal_earlier_and_confirm(self):
        r = PreparedRecovery()
        r.observe(1, 73, (1, 0))
        self.assertEqual(r.choose(1, 73, (1, 0), False, 1000, "STICK_UP", False)[1], ("Y 8",))
        r.observe(2, 120, (1, 85))
        self.assertEqual(r.used, 1)
        self.assertIsNone(r.low_since)

    def test_arts_require_charge_and_threat(self):
        h = PreparedHunter(1002, 0)
        h.observe(1, (7, 3), 0, 0)
        args = (1, 900, (1, 0), True, "STICK_UP")
        self.assertFalse(h.defensive_art(*args))
        h.meters = (410, 250, 0, 420, 250, 0)
        self.assertIn("RIGHT 6 2", h.defensive_art(*args))
        self.assertFalse(h.defensive_art(*args))

    def test_only_replant_a_contact_vault(self):
        h = PreparedHunter(807, 2)
        args = (True, "STICK_LEFT", 900, 0, 600)
        self.assertFalse(h.landing(1, (1, 266), *args))
        self.assertFalse(h.landing(2, (1, 236), *args))
        self.assertEqual(h.landing(2.3, (1, 266), *args), ("STICK_LEFT 13", "R 24 5"))
        self.assertFalse(h.landing(2.4, (1, 266), *args))
        self.assertFalse(h.landing(2.7, (64, 20), *args))
        self.assertFalse(h.landing(2.9, (1, 0), *args))

    def test_charge_sidestep_then_stop(self):
        h = PreparedHunter(1002, 4)
        args = ((1, 0), 910, True, 720, "STICK_UP", 0, 150, 0, [0]*16)
        h.observe(1, (7, 3), 0, 0)
        self.assertIn("B 6 2", h.play(1, *args)[1])
        for i in range(36):
            h.observe(1.1+i*.1, (2, 3), 0, 900)
            if i == 3:
                self.assertIn("R 340 10", h.play(1.4, *args)[1])
                self.assertEqual(h.events[-1][1], "charge recovery")
        h.below = True
        self.assertEqual(h.play(4.6, *args)[1], ("STICK_LEFT 10",))
        h.observe(5, (2, 3), 0, 0, False)
        self.assertLess(h.end_rush, 0)

    def test_dose_is_spent_on_miss_and_cleared_on_cart(self):
        h = PreparedHunter(807, 4)
        c = [0]*16
        self.assertEqual(h.draw_button(c, 600), "R 340 10")
        c[12] = 1
        self.assertEqual(h.draw_button(c, 600), "R 45 10")
        self.assertEqual(h.technique_input(1, 2, 16, 2, 1, c, 600, 780), ("A 7",))
        c[13] = 1
        self.assertFalse(h.technique_input(1.2, 2, 24, 2, 1, c, 600, 780))
        self.assertEqual(h.draw_button(c, 600), "R 340 10")
        c[12] += 1
        h.cart(c)
        self.assertFalse(h.has_dose(c))
        self.assertFalse(h.technique_input(10, 2, 26, 3, 1, c, 600, 780))


class PreparedEvidence(unittest.TestCase):
    def row(self, t, action=(1, 0), hp=150, area=7, starts=0, shots=0, mv=0):
        return [t, list(action), 0, 0, [starts, shots, 0, 0], hp, 5300, 900, area, 7,
                [], 0, 0, 900] + [0]*13 + [mv]

    def test_verified_camp_preparation(self):
        from audit_greatbow_prepared import preparation
        rows = [self.row(0, hp=100, area=0), self.row(4, (1, 85), area=0),
                self.row(8, area=0), self.row(33)]
        rows[0][7] = rows[0][13] = 600
        d = dict(rows=rows, hp=5300, prepared=[8, 150, 900, 900, "cold", 1],
                 setup={"stage": 22}, inputs=[[2, "Y 9"]], met=33,
                 wheel=[[1, "ancient"], [6, "cold"]])
        self.assertEqual(preparation(d)[0], 33)
        rows[1][5] = rows[2][5] = 100
        with self.assertRaises(ValueError):
            preparation(d)

    def test_opening_excludes_camp_and_late_damage(self):
        from audit_greatbow_prepared import window
        rows = [self.row(t) for t in (0, 45, 134.99, 135.05)]
        rows[1][6], rows[2][6], rows[3][6] = 5250, 5200, 5100
        self.assertEqual(window(rows, rows[1])["net_hp"], 50)
        self.assertFalse(window(rows[:-1], rows[1])["complete"])

    def test_vault_chain_requires_unbroken_sequence(self):
        from audit_greatbow_prepared import vaults
        chain = [self.row(0), self.row(1, (1, 236)), self.row(2.5, (1, 266)),
                 self.row(3.4, (16, 2), starts=1), self.row(5.6, starts=1, shots=1, mv=200)]
        self.assertNotIn("motion", vaults(chain)[0])
        hit = self.row(5.79, starts=1, shots=1, mv=200)
        hit[4][2] = 1
        hit[6] -= 48
        self.assertEqual(vaults(chain+[hit])[0]["motion"], 200)
        self.assertEqual(vaults(chain+[hit])[0]["nearby_hp_drop"], 48)
        self.assertNotIn("release", vaults(chain[:3]+[self.row(3, (64, 1))]+chain[3:])[0])
        self.assertNotIn("release", vaults(chain[:2]+chain[3:])[0])
        self.assertNotIn("release", vaults(chain[:4]+[self.row(4, starts=2)]+chain[4:])[0])


if __name__ == "__main__":
    unittest.main()
