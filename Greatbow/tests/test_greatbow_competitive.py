"""Test the comparisons without starting the game or loading a save."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from audit_greatbow_competitive import ARMS, committed, pursuit_stall, shared_area, same_hp, summarize, tag


def hunt(hp, net, seconds, faints=3):
    return dict(net_hp=net, together=dict(seconds=seconds, net=net), clear_s=seconds if net == hp else None,
                net_hp_per_min=60*net/seconds, health=dict(seconds=seconds, damage=net,
                hp_start=hp, hunter_lost=100, faints=faints))


def sample(shot, motion, guard=0):
    row = [None]*30
    row[2], row[4], row[27], row[28], row[29] = 4, [shot, shot], 165, guard, [motion, 32, 0]
    return row


class CompetitiveTests(unittest.TestCase):
    def test_tags(self):
        self.assertEqual(len({tag(a, r) for a in ARMS for r in "ABC"}), 15)
        self.assertEqual(tag("revised", "B"), "great_26_2_NewPrecisionAuditB0-206-1")
        self.assertEqual(tag("bow", "A"), "bow_17_4_NewControlAuditA0-206-1")

    def test_failed_quests_count_in_rate_but_not_clear_times(self):
        report = summarize([hunt(800, 800, 600, 1), hunt(920, 100, 300)])
        self.assertEqual(report["pooled_net_hp_per_min"], 60)
        self.assertEqual(report["median_clear_s"], 600)
        self.assertEqual(report["faints"], 4)
        self.assertEqual(report["clears"], 1)

    def test_stalled_pursuit_excludes_combat_and_faints(self):
        def row(t, area=5, monster=7, hp=90, x=0):
            return [t, None, None, None, None, hp, 860, 400, area, monster, [x, 0, 1]]
        self.assertEqual(pursuit_stall([row(0), row(95, x=4, monster=6)]), 95)
        self.assertEqual(pursuit_stall([row(0), row(95, area=7), row(200),
                                        row(300, hp=0), row(410), row(590, x=100)]), 0)

    def test_separate_pursuit_and_carts(self):
        def row(t, hp, left, area):
            return [t, None, None, None, None, hp, left, 500, area, 5]
        rows = [row(0, 100, 800, 5), row(12, 0, 750, 5), row(20, 100, 750, 1),
                row(55, 100, 800, 5), row(60, 90, 740, 5)]
        self.assertEqual(shared_area(rows), dict(seconds=17, net=110))

    def test_no_overlap(self):
        self.assertIsNone(same_hp([hunt(800, 200, 60)], [hunt(920, 100, 60)]))

    def test_equal_weight_for_common_hp(self):
        left = [hunt(800, 200, 60), hunt(800, 100, 120), hunt(860, 60, 60)]
        right = [hunt(800, 90, 60), hunt(860, 30, 60), hunt(920, 600, 60)]
        self.assertEqual(same_hp(left, right), dict(hp=[800, 860], revised_n=3,
                         peer_n=2, revised_rate=80, peer_rate=60))

    def test_shots_are_counted_once(self):
        self.assertEqual(committed([sample(1, 180), sample(1, 180), sample(2, 185)]),
                         {"180": 1, "185": 1})

    def test_guard_is_excluded(self):
        with self.assertRaisesRegex(ValueError, "armor"):
            committed([sample(1, 165, 1)])
