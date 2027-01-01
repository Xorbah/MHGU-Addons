"""Regression tests for the Greatbow field log ordering."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from audit_greatbow_precision import contact_counts


class HitAccounting(unittest.TestCase):
    first = "[moves] 200 pl ab do 0010:000 param 1"
    confirmed = "[moves] 201 pl ab is 0010:000 (2.0 s)"
    close = "[shotpos] shell 0c10 at 1 2 3, target 0abc, age 1.002 0.000"
    flight = "[shotpos] shell 0c10 at 4 5 6, target 0abc, age 8.003 7.000"

    def count(self, *lines):
        return contact_counts("\n".join(lines), "0xabc")

    def test_first_point_blank_contact(self):
        self.assertEqual(self.count(self.first, self.close, self.confirmed), ([1], 1))

    def test_contact_on_both_shots(self):
        self.assertEqual(self.count(self.confirmed, self.flight, self.first, self.close,
                                    self.confirmed), ([1, 1], 1))

    def test_older_shell_stays_with_previous_shot(self):
        self.assertEqual(self.count(self.confirmed, self.first, self.flight, self.confirmed),
                         ([1, 0], 0))

    def test_unconfirmed_requests_and_wrong_targets(self):
        self.assertEqual(self.count(self.first, self.first, self.confirmed,
                                    self.close.replace("0abc", "0def")), ([0], 0))
        with self.assertRaisesRegex(ValueError, "Unconfirmed"):
            self.count(self.first, self.close)

    def test_multiple_contacts_and_stale_request(self):
        self.assertEqual(self.count(self.confirmed, self.flight, self.first, self.close,
                                    self.confirmed.replace("201", "210")), ([2, 0], 0))
