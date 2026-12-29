"""Verify launch and replant attribution from sampled Brace state."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from audit_greatbow_brace import events, compare


def sample(t, phase, *, drawn=1, shots=1, perfect=0, queued=0, fired=1, recovery=32):
    r = [0] * 30
    r[0], r[2], r[4] = t, phase, [drawn, shots, 0, 0]
    r[25], r[26], r[29] = recovery, [0, perfect, queued, 0], fired
    return r


class BraceAudit(unittest.TestCase):
    def test_two_samples_of_one_shot_one_replant(self):
        rows = [sample(1, 4, perfect=1, recovery=24),
                sample(1.7, 4, perfect=1, recovery=24, queued=1),
                sample(1.8, 1, drawn=2, fired=0),
                sample(6.6, 4, drawn=2, shots=2)]
        outcome = events(rows, True)
        self.assertEqual(len(outcome["launches"]), 2)
        self.assertFalse(outcome["launches"][0]["after_buffer"])
        self.assertTrue(outcome["launches"][1]["after_buffer"])
        self.assertEqual(outcome["buffered"], [1])
        self.assertEqual(outcome["replants"], [1])

    def test_interruption_and_later_manual_plant(self):
        rows = [sample(1, 4, queued=1), sample(1.1, 0), sample(1.2, 1, drawn=2)]
        self.assertFalse(events(rows, True)["replants"])
        self.assertFalse(events([rows[0], sample(3, 1, drawn=2)], True)["replants"])

    def test_no_launch_and_legacy_bytes(self):
        self.assertFalse(events([sample(1, 4, fired=0)], True)["launches"])
        outcome = events([sample(1, 4, queued=1, perfect=1)], False)
        self.assertFalse(outcome["buffered"])
        self.assertIsNone(outcome["launches"][0]["perfect"])

    def test_short_recovery_requires_perfect(self):
        with self.assertRaises(ValueError):
            events([sample(1, 4, recovery=24)], True)

    def test_missing_pairs_are_rejected(self):
        with self.assertRaises(ValueError):
            compare([])


if __name__ == "__main__":
    unittest.main()
