"""A launch should be counted once even if recovery lasts many samples."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from audit_greatbow_balance import aggregate, releases


def sample(number, phase, mv, ticks):
    row = [None]*32
    row[2], row[4], row[27], row[31] = phase, [number, number, 0, 0], 175, [mv, ticks, 0]
    return row


class BalanceTests(unittest.TestCase):
    def test_releases(self):
        rows = [sample(0, 3, 0, 0), sample(1, 4, 180, 32), sample(1, 4, 180, 32),
                sample(1, 0, 180, 32), sample(2, 4, 195, 24)]
        self.assertEqual(releases(rows), {(180, 32): 1, (195, 24): 1})

    def test_incomplete_grid(self):
        with self.assertRaisesRegex(ValueError, "Unbalanced"):
            aggregate([dict(controller="one", recorder="two", field_controller="a", policies={},
                            profile="control", quest=807)])

    def test_different_controller(self):
        with self.assertRaisesRegex(ValueError, "Mixed"):
            aggregate([dict(controller=name, recorder="same") for name in ("a", "b")])
