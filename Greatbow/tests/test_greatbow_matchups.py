"""Regression checks for the matchup test hunter and its evidence reader."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from greatbow_field_tactics import pivot
from greatbow_matchups import Matchup
from audit_greatbow_punish import verify_choices, trace
from audit_greatbow_hunts import planted_pose
from audit_greatbow_matchups import CUES


def advance(p, motion, frames, start=0):
    for i in range(frames + 1):
        p.observe(start + i/10, motion, 0, 0)


def decide(p, t, distance=900, height=0):
    return p.choose(t, (1, 0), distance, True, 600, "STICK_UP", height, 100)[1]


class Matchups(unittest.TestCase):
    def test_diablos_needs_a_close_turn(self):
        for transition in [(2, 3), (6, 0), (2, 1)]:
            p = Matchup(1002)
            advance(p, (7, 0), 20)
            self.assertFalse(decide(p, 2))
            p.observe(2.1, transition, 0, 0)
            self.assertNotIn("R 45 10", decide(p, 2.1, 1350))
            p.observe(2.3, transition, 0, 0)
            self.assertEqual("R 45 10" in decide(p, 2.3), transition == (2, 3))

    def test_maccao_close_on_flat_terrain_or_stay_below_the_body(self):
        for height in (0, -80):
            p = Matchup(206, close_range=False)
            advance(p, (10, 175), 8)
            self.assertNotIn("R 45 10", decide(p, .8, 420, height))
            advance(p, (10, 175), 9, .9)
            commands = decide(p, 1.8, 1200, height)
            if height == 0:
                self.assertEqual(commands, ("STICK_UP 9",))
                advance(p, (10, 175), 15, 1.9)
                self.assertIn("R 45 10", decide(p, 3.4, 475, height))
            else:
                self.assertIn("R 45 10", commands)
            self.assertFalse(decide(p, 3.5, 400, height))

    def test_close_range_is_limited_to_flat_maccao_trips(self):
        p = Matchup(206)
        advance(p, (10, 175), 20)
        self.assertEqual(decide(p, 2, 410), ("STICK_UP 9",))
        self.assertIn("R 45 10", decide(p, 2, 285))
        p = Matchup(206, close_range=True)
        advance(p, (10, 175), 20)
        self.assertIn("R 45 10", decide(p, 2, 1070, -75))
        p = Matchup(807, close_range=True)
        advance(p, (10, 83), 4)
        self.assertIn("R 45 10", decide(p, .4, 950))

    def test_no_late_or_downhill_plant(self):
        p = Matchup(206)
        advance(p, (10, 175), 20)
        self.assertEqual(decide(p, 2, 400, 70), ("STICK_UP 9",))
        self.assertFalse(decide(p, 2, 250, 70))
        advance(p, (10, 175), 34, 2.1)
        self.assertFalse(decide(p, 5.5, 400))

    def test_rathian_roar_and_approach_are_separate_and_not_free_replants(self):
        p = Matchup(807)
        advance(p, (2, 9), 3)
        self.assertIn("R 45 10", decide(p, .3))
        self.assertNotIn("R 45 10", decide(p, .4))
        advance(p, (1, 0), 3, .5)
        self.assertIn("R 45 10", decide(p, .8))
        self.assertEqual([d["reason"] for d in p.decisions], ["approach", "roar"])
        self.assertNotIn("R 45 10", decide(p, .9))
        p.observe(1, (2, 1), 0, 0)
        self.assertFalse(decide(p, 1))

    def test_species_rules_do_not_leak(self):
        for q, move, expected in [(910, 1, True), (910, 14, False), (1006, 1, False),
                                  (1020, 46, True), (1020, 16, False), (807, 4, False)]:
            p = Matchup(q)
            advance(p, (7, move), 40)
            self.assertEqual("R 45 10" in decide(p, 4), expected)

    def test_lead_only_in_late_draw_across_continuous_motion(self):
        for motion in ((10, 83), (7, 2)):
            p = Matchup(807)
            for i in range(5):
                p.observe(i/10, motion, 50*i, 0)
            self.assertEqual(p.aim(0, 900, 0, 60), pivot(0, 900, 0))
            self.assertEqual(bool(p.aim(0, 900, 0, 110)), motion == (7, 2))
            p.observe(.5, (2, 0), 250, 0)
            self.assertFalse(p.aim(0, 900, 0, 110))
            p.observe(.6, (2, 0), 260, 0, False)
            self.assertFalse(p.aim(0, 900, 0, 110))

    def test_missing_rendered_release_does_not_join_separate_plants(self):
        def pose(phase, tick, count, fired, x):
            return f"[gb-pose] {phase} {tick} {count} {fired} 0 " + f"{x} 0 0 " * 4
        lines = [pose(2, 119, 5, 0, 0), pose(4, 0, 5, 0, 0),
                 pose(2, 1, 5, 0, 1050), pose(4, 0, 6, 1, 1050)]
        shots = planted_pose("\n".join(lines))
        self.assertEqual(len(shots), 1)
        self.assertEqual(shots[0]["boots_cm"], 0)
        self.assertEqual(shots[0]["tip_cm"], 0)

    def test_expired_probe_is_logged_as_a_miss_even_if_arrow_hits_later(self):
        def row(t, counts, motion):
            r = [None]*19
            r[0], r[4], r[5], r[8], r[9], r[18] = t, counts, 100, 5, 5, motion
            return r
        rows = [row(0, [0, 0, 0], [10, 175]), row(.2, [0, 0, 0], [10, 175]),
                row(.4, [1, 0, 0], [2, 20]), row(5.2, [1, 1, 1], [2, 20])]
        choices = [dict(at=.2, since=0, source=[10, 175], motion=[10, 175],
                        reason="knockdown", distance=510, height=-10)]
        native = dict(release_actions=1, contacts=1, hit_releases=1, unattributed_contacts=0)
        with self.assertRaises(ValueError):
            trace(rows, 206, choices, native)
        events, _ = trace(rows, 206, choices, native, record_expired=True)
        self.assertEqual(events[0]["reason"], "expired knockdown")
        self.assertFalse(events[0]["hit_while_down"])
        self.assertEqual(events[0]["contact"], 5.2)

    def test_special_cues_are_opt_in_and_checked(self):
        def sample(t):
            r = [None]*19
            r[0], r[5], r[8], r[9], r[18] = t, 100, 2, 2, [1, 0]
            return r
        d = dict(quest=807, inputs=[[.2, "R 45 10"]], rows=[sample(0), sample(.2)],
                 decisions=[dict(at=.2, since=0, source=[1, 0], motion=[1, 0], reason="roar")])
        verify_choices(d, cues=CUES)
        with self.assertRaises(ValueError):
            verify_choices(d)
        d["decisions"][0]["reason"] = "knockdown"
        with self.assertRaises(ValueError):
            verify_choices(d, cues=CUES)


if __name__ == "__main__":
    unittest.main()
