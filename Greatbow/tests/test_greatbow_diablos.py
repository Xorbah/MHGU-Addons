"""Diablos trial accounting. No game, capture or save required."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from audit_greatbow_diablos import heavy_braces, interrupted_draws
from audit_greatbow_guard import guard_events
from audit_greatbow_handling import check_handling


def sample(phase, *, draw=1, shot=0, action=(16, 2), hp=100, perfect=0, guard=0, art=0):
    row = [None] * 33
    row[:6] = [1., list(action), phase, 12, [draw, shot], hp]
    row[10], row[18], row[19] = [0, 0, 0], [7, 4], [perfect]
    row[14] = [0] * 16
    row[22], row[23], row[29], row[32] = 0, [1, 2, 3], [art, 0, 0], guard
    return row


class DiablosTests(unittest.TestCase):
    def test_only_ordinary_nonlethal_unprotected_pulls_qualify(self):
        for phase, reaction, kwargs, reason in [
                (2, 4, {}, "guard_candidate"), (2, 17, {}, "guard_candidate"),
                (2, 4, {"hp": 0}, "faint"), (1, 4, {}, "plant"), (3, 4, {}, "hold"),
                (2, 6, {}, "other_pull"), (2, 12, {}, "other_pull"),
                (2, 4, {"perfect": 1}, "after_perfect"), (2, 4, {"guard": 1}, "already_guarded"),
                (2, 4, {"art": 1}, "art")]:
            with self.subTest(reason=reason, reaction=reaction):
                rows = [sample(0, draw=0), sample(phase), sample(0, action=(64, reaction), **kwargs)]
                self.assertEqual(interrupted_draws(rows)[0]["stop"], reason)

    def test_release_or_new_draw_is_not_an_interruption(self):
        for end in (sample(0, shot=1, action=(64, 4)), sample(0, draw=2, action=(64, 4))):
            self.assertFalse(interrupted_draws([sample(2), end]))

    def test_guard_credit_requires_same_draw_and_confirmed_contact(self):
        rows = [sample(2), sample(2, guard=1, hp=30)]
        miss = guard_events(rows + [sample(4, guard=1, shot=1)], counter=32, contacts=[0])[0]
        self.assertTrue(miss["released"])
        self.assertFalse(miss["hit"])
        later = guard_events(rows + [sample(4, draw=2, guard=1, shot=1)], counter=32, contacts=[1])[0]
        self.assertFalse(later["released"])
        hit = guard_events(rows + [sample(4, guard=1, shot=1)], counter=32, contacts=[1])[0]
        self.assertTrue(hit["hit"])
        with self.assertRaisesRegex(ValueError, "Second guard"):
            guard_events(rows + [sample(2, guard=2)], counter=32, contacts=[])

    def test_quicker_recovery_is_confined_to_its_arm(self):
        row = sample(4, shot=1)
        row[31] = [185, 18, 0]
        self.assertEqual(check_handling([row], "Recovery25")["recovery_ticks"], {"18": 1})
        for arm in ("Precision", "Pivot", "Guard185"):
            with self.assertRaisesRegex(ValueError, "recovery"):
                check_handling([row], arm)
        row[31] = [180, 32, 0]
        with self.assertRaisesRegex(ValueError, "recovery"):
            check_handling([row], "Recovery25")

    def test_heavy_brace_needs_native_confirmation_and_same_draw_contact(self):
        block = sample(2)
        block[19] = [1, 0, 14, 480, 540, 25]
        release = sample(4, shot=1)
        release[19] = block[19][:]
        rows = [sample(2), block, release]
        self.assertTrue(heavy_braces(rows, [1])[0]["hit"])
        self.assertFalse(heavy_braces(rows, [0])[0]["hit"])
        release[4][0] += 1
        self.assertFalse(heavy_braces(rows, [1])[0]["released"])
        block[19][2] = 15
        with self.assertRaisesRegex(ValueError, "timing"):
            heavy_braces(rows, [1])
        block[19][5] = 4
        self.assertFalse(heavy_braces(rows, [1]))
