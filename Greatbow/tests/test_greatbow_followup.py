"""Regression checks for decisions and independently recorded player results."""
import sys
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from greatbow_followup import FollowupHunter
from audit_greatbow_followup import player_result, support_events, verify


class FollowupTests(unittest.TestCase):
    def setUp(self):
        self.h = FollowupHunter(807, 4)
        self.h.observe(0, (2, 2), 0, 800)
        self.c = [0]*16
        self.c[12] = 1

    def sample(self, draws=2, fired=1, x=0, z=800, height=0, yaw=0, art=False):
        self.h.sample(x, z, height, yaw, art, draws, fired, self.c)

    def press(self, tick, t=1.0):
        return self.h.technique_input(t, 2, tick, 2, 1, self.c, 600, 800)

    def test_support_uses_current_line_near_release(self):
        self.sample()
        self.assertFalse(self.press(16))
        self.assertFalse(self.press(96))
        self.assertEqual(self.press(99), ("A 6",))
        self.assertFalse(self.press(101, 1.1))
        self.assertEqual(self.press(109, 1.3), ("A 6",))
        self.assertFalse(self.press(116, 1.7))

    def test_unsafe_bearings_and_art_do_not_consume_dose(self):
        for kw in (dict(z=45), dict(z=-800), dict(z=2200), dict(height=-500),
                   dict(yaw=16384), dict(art=True)):
            self.sample(**kw)
            self.assertFalse(self.press(100))
        self.h.below = True
        self.sample()
        self.assertFalse(self.press(105))
        self.assertTrue(self.h.dose)
        self.h.below = False
        self.assertTrue(self.press(111))

    def test_interrupted_load_survives_until_actual_release(self):
        self.sample()
        self.c[13] = 1
        self.sample()
        self.assertFalse(self.press(109))
        self.sample(draws=3)
        self.assertTrue(self.h.dose)
        self.assertIsNone(self.h.loaded)
        self.c[13] += 1
        self.sample(draws=3)
        self.sample(draws=3, fired=2)
        self.assertFalse(self.h.dose)
        self.assertEqual(self.h.draw_button(self.c, 500), "R 340 10")

    def test_cart_clears_dose_and_old_counters(self):
        self.sample()
        self.h.cart(self.c)
        self.sample()
        self.assertFalse(self.press(110))

    def test_close_landing_buffers_replant_instead_of_another_roll(self):
        h = FollowupHunter(1002, 2)
        h.observe(0, (2, 3), 0, 100)
        args = (True, "STICK_UP", 53, 0, 440)
        self.assertFalse(h.landing(.1, (1, 266), *args))
        self.assertFalse(h.landing(.3, (1, 236), *args))
        self.assertEqual(h.landing(.4, (1, 266), *args), ("STICK_UP 11",))
        self.assertIn("R 21 2", h.landing(1.2, (1, 266), *args))
        self.assertFalse(h.play(1.3, (1, 0), 53, True, 550, "STICK_UP", 0, 120, 0, self.c)[1])
        self.assertFalse(h.landing(1.4, (64, 4), *args))
        self.assertFalse(h.landing(1.5, (1, 0), *args))

    def test_ground_ledge_or_lost_target_cancels_landing(self):
        for action in ((4, 25), (64, 17), (256, 0)):
            h = FollowupHunter(807, 2)
            h.observe(0, (2, 2), 0, 500)
            args = (True, "STICK_LEFT", 600, 0, 600)
            h.landing(.5, (1, 236), *args)
            h.landing(.6, (1, 266), *args)
            h.landing(.7, action, *args)
            self.assertFalse(h.landing(1.4, (1, 0), *args))

    def test_scripted_runs_cannot_be_player_results(self):
        p = dict(recorder="passive-v1", setup={"source": "player"}, inputs=[])
        with self.assertRaises(ValueError):
            player_result(p, "[control] STICK_LEFT 8 at frame 6")
        with self.assertRaises(ValueError):
            player_result(dict(p, inputs=[[1, "A 6"]]), "")
        with self.assertRaises(ValueError):
            player_result(dict(p, policy_hash="abc"), "")

    def test_support_event_timing_and_interruptions(self):
        def sample(t, draw, load, shots, acted=0, action=16):
            r = [None]*26
            r[0], r[1], r[3], r[4], r[5], r[8], r[9] = t, [action, 0], 99, [draw, shots], 50, 2, 2
            r[25] = [0]*13+[load, acted]
            return r

        rows = [sample(0, 1, 0, 0), sample(1, 1, 1, 0), sample(1.1, 1, 1, 0, action=64),
                sample(5, 2, 1, 0), sample(8, 2, 2, 0), sample(8.7, 2, 2, 1, 1)]
        first, second = support_events(rows)
        self.assertNotIn("release", first)
        self.assertEqual(second["lead_s"], .7)
        self.assertEqual(second["activation"], 8.7)

    def test_incomplete_grid_is_rejected(self):
        with self.assertRaises(ValueError):
            verify([])


if __name__ == "__main__":
    unittest.main()
