"""Decision tests for the isolated Greatbow test hunter."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from greatbow_punish import Punish, IMPACT, RECOVERY


def hunt(p, t, motion=(7, 9), *, pos=0, dist=720, st=600, hp=90, act=(1, 0), height=0):
    p.observe(t, motion, pos, 0)
    return p.choose(t, act, dist, True, st, "STICK_UP", height, hp)[1]


def draw(commands):
    return any(c.startswith("R ") for c in commands)


class Windows(unittest.TestCase):
    def test_no_free_shot_at_spawn_or_after_brief_flinch(self):
        p = Punish(807)
        for i in range(60):
            self.assertFalse(draw(hunt(p, i/10, (2, 2) if i < 30 else (10, 7))))
        self.assertFalse(p.decisions)

    def test_stopped_after_attack_once(self):
        p = Punish(807)
        for i in range(33):
            self.assertFalse(draw(hunt(p, i/10)))
        self.assertTrue(draw(hunt(p, 3.31)))
        self.assertFalse(draw(hunt(p, 3.42)))
        self.assertFalse(draw(hunt(p, 3.5, (2, 2))))
        self.assertEqual(p.decisions[0]["reason"], "follow-through")

    def test_still_moving_then_settled(self):
        p = Punish(807)
        for i in range(40):
            self.assertFalse(draw(hunt(p, i/10, pos=i*140)))
        self.assertTrue(draw(hunt(p, 4.15, (2, 2), pos=39*140)))
        self.assertEqual(p.decisions[0]["reason"], "after attack")

    def test_followup_attack_and_lost_target_clear_opening(self):
        for interrupt in ("gap", "combo", "apart", "timeout"):
            p = Punish(807)
            for i in range(26):
                p.observe(i/10, (7, 9), 0, 0)
            if interrupt == "gap":
                self.assertFalse(draw(hunt(p, 4.0, (2, 2))))
            elif interrupt == "combo":
                self.assertFalse(draw(hunt(p, 2.6, (7, 19))))
            elif interrupt == "apart":
                p.observe(2.6, (2, 2), 0, 0, False)
                self.assertFalse(draw(hunt(p, 2.7, (2, 2))))
            else:
                for i in range(26, 41):
                    p.observe(i/10, (2, 2), 0, 0)
                self.assertFalse(draw(hunt(p, 4.1, (2, 2))))

    def test_down_needs_confirmation_and_expires(self):
        for q, motion, limit in ((807, (10, 83), 1.7), (206, (10, 175), 5.3)):
            p = Punish(q)
            self.assertFalse(draw(hunt(p, 0, motion)))
            self.assertTrue(draw(hunt(p, .09, motion)))
            self.assertFalse(draw(hunt(p, .18, motion)))
            p = Punish(q)
            for i in range(round(limit*10)+1):
                p.observe(i/10, motion, 0, 0)
            self.assertFalse(draw(hunt(p, limit+.1, motion)))
            self.assertFalse(draw(hunt(p, limit+.2, (2, 2))))

    def test_bad_footing_stamina_or_reaction_does_not_spend_window(self):
        p = Punish(807)
        p.observe(0, (10, 83), 0, 0)
        for i, changes in enumerate((dict(st=100), dict(hp=10), dict(height=250),
                                     dict(dist=2200), dict(act=(64, 4)))):
            self.assertFalse(draw(hunt(p, .1+i*.1, (10, 83), **changes)))
        self.assertTrue(draw(hunt(p, .6, (10, 83))))

    def test_brace_is_timed_and_once_per_draw(self):
        p = Punish(807)
        p.observe(0, (7, 19), 0, 0)
        self.assertFalse(p.guard(0, 1, 500, 600))
        self.assertFalse(p.guard(.15, 1, 500, 110))
        self.assertEqual(p.guard(.15, 1, 500, 600), ("B 5",))
        self.assertFalse(p.guard(.16, 1, 500, 600))
        self.assertFalse(p.guard(1.2, 2, 500, 600))

    def test_model_uses_known_impact_before_recovery(self):
        for q, attacks in RECOVERY.items():
            for attack, end in attacks.items():
                self.assertGreater(end, IMPACT[q][attack])


if __name__ == "__main__":
    unittest.main()
