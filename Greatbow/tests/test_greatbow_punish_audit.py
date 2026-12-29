"""Tests for the punish-window replay reader."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from audit_greatbow_punish import check_grid, trace, verify_choices


def sample(time, counts, motion=(10, 83)):
    row = [None] * 19
    row[0], row[4], row[5], row[8], row[9], row[18] = time, counts, 100, 2, 2, list(motion)
    return row


class Replay(unittest.TestCase):
    def setUp(self):
        self.rows = [sample(0, [0, 0, 0]), sample(.2, [1, 0, 0])]
        self.rows.extend(sample(i/10, [1, 0, 0]) for i in range(3, 50))
        self.rows.extend([sample(5, [1, 1, 0]), sample(5.2, [1, 1, 1])])
        self.choices = [dict(reason="knockdown", at=.1, since=0, source=[10, 83],
                             motion=[10, 83], distance=700, height=10)]
        self.shots = dict(release_actions=1, contacts=1, hit_releases=1, unattributed_contacts=0)

    def replay(self):
        events, spans = trace(self.rows, 807, self.choices, self.shots)
        return events[0]["hit_while_down"]

    def test_contact_during_same_down(self):
        self.assertTrue(self.replay())

    def test_contact_after_recovery_or_new_down(self):
        for i in (-1, -2):
            self.rows[i][18] = [2, 1]
            self.assertFalse(self.replay())
            self.rows[i][18] = [10, 83]

    def test_gap_or_area_change_breaks_observation(self):
        self.rows[6][8] = 3
        self.assertFalse(self.replay())
        del self.rows[5:15]
        self.assertFalse(self.replay())

    def test_reject_unconfirmed_decision_and_wrong_actor(self):
        self.choices[0]["at"] = .01
        with self.assertRaises(ValueError):
            self.replay()
        self.choices[0]["at"] = .1
        self.shots["contacts"] = 0
        with self.assertRaises(ValueError):
            self.replay()

    def test_accepted_transition_and_intervening_combo(self):
        rows = [sample(i/10, [0, 0, 0], (7, 9) if i < 23 else (2, 2)) for i in range(26)]
        d = dict(quest=807, inputs=[[2.5, "STICK_UP 13", "R 45 10"]], rows=rows,
                 decisions=[dict(reason="after attack", at=2.5, source=[7, 9],
                                 since=0, motion=[2, 2])])
        verify_choices(d)
        rows[22][18] = [7, 2]
        with self.assertRaises(ValueError):
            verify_choices(d)

    def test_reject_pull_without_decision(self):
        with self.assertRaises(ValueError):
            verify_choices(dict(quest=807, inputs=[[.2, "R 45 10"]], decisions=[], rows=[]))

    def test_duplicate_cell_cannot_replace_zero(self):
        duplicate = dict(group="NewWait1", quest=807)
        with self.assertRaises(ValueError):
            check_grid([duplicate, duplicate], {("NewWait1", 807), ("NewWait2", 807)})


if __name__ == "__main__":
    unittest.main()
