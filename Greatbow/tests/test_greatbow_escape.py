"""Post-launch inputs and telemetry for the optional Diablos defense trial."""
import sys
import unittest
from hashlib import sha256
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1] / "tools"
sys.path.insert(0, str(TOOLS))
from audit_greatbow_escape import annotate, outcomes, replay
from greatbow_escape import EscapeHunter
from greatbow_escape_recorder import CONTROLLER, instrument
from greatbow_guild_recorder import guild_recorder


def setup(motion=(7, 4), head=100, previous=1550):
    h = EscapeHunter(1002)
    h.observe(0, motion, 0, previous)
    h.observe(.1, motion, 0, 1500)
    h.pose((0, 0, 1500), 0, {103: (head, 180, 1200)})
    return h


def fire(h, phase=4, tick=2, stamina=195):
    return h.after_shot(.1, phase, tick, 1, (16, 0), 1500, stamina, 0, 1500)


def poll(h, t=.7, phase=4, tick=19, shots=1, action=(16, 0), view=0):
    return h.evade(t, phase, tick, shots, action, 195, view)


class EscapeTests(unittest.TestCase):
    def test_never_move_during_draw_or_force_step(self):
        h = setup()
        for phase in (1, 2, 3):
            self.assertFalse(fire(h, phase))
            self.assertIsNone(poll(h, phase=phase))
        self.assertFalse(fire(h))
        self.assertIsNone(poll(h, .35, tick=10))
        self.assertEqual(poll(h, .5, tick=15)[1], ("STICK_RIGHT 12",))
        self.assertEqual(poll(h)[1], ("STICK_RIGHT 18", "B 7 1"))
        self.assertFalse(fire(h))

    def test_away_from_head_and_camera_relative(self):
        h = setup(head=-90)
        fire(h)
        self.assertEqual(poll(h, view=90)[1][0], "STICK_UP 18")
        self.assertIsNone(poll(h, .75, 0, 0, action=(1, 6)))
        self.assertIsNone(poll(h, 1.2, 0, 0, action=(1, 0)))

    def test_retry_only_once_and_only_when_ready(self):
        h = setup()
        fire(h)
        self.assertTrue(poll(h))
        self.assertIsNone(poll(h, 1.05))
        self.assertTrue(poll(h, 1.1, 0, 0, action=(1, 0)))
        self.assertIsNone(poll(h, 1.46, 0, 0, action=(1, 0)))

    def test_cancel_when_interrupted_or_stale(self):
        for kwargs in (dict(action=(64, 4)), dict(t=1.6), dict(phase=1), dict(shots=2)):
            h = setup()
            fire(h)
            self.assertIsNone(poll(h, **kwargs))
            self.assertIsNone(h.escape)
        for time, present in ((.2, False), (.7, True)):
            h = setup()
            fire(h)
            h.observe(time, (7, 4), 0, 1500, present)
            self.assertIsNone(poll(h))

    def test_keep_normal_recovery_for_passes_and_low_stamina(self):
        self.assertEqual(fire(setup(previous=1300)), ("B 5",))
        for h, stamina in ((setup((0, 1)), 195), (setup(), 100)):
            self.assertFalse(fire(h, stamina=stamina))
            self.assertIsNone(h.escape)

    def test_confirm_actions_separately_from_inputs(self):
        s = dict(shot=1, at=4, motion=[7, 4], requested=False, step=0,
                 complete=True, rolled=False, lost=74, heavy=True)
        run = dict(exit_samples=[s])
        plan = [4.05, "escape plan", 1, 2, 1]
        annotate(run, [plan, [4.6, "escape roll", 1, 18, "STICK_LEFT"]])
        self.assertEqual(outcomes([s])["attempts"], 1)
        self.assertEqual(outcomes([s])["confirmed"], 0)
        s["rolled"] = True
        self.assertEqual(outcomes([s])["confirmed"], 1)
        s["complete"] = False
        self.assertIsNone(outcomes([s])["mean_loss"])

    def test_replay_uses_only_pose_available_at_decision(self):
        def row(now, tick, count, hp):
            return [now, [16, 0], 4, tick, [1, count], hp, 5000, 195, 3, 3,
                    [0, 0, 0, 0, 0, 1500]] + [None]*7 + [[7, 4]]

        sample = dict(shot=1, at=.1)
        data = dict(rows=[row(0, 0, 0, 100), row(.1, 1, 1, 100), row(.2, 4, 1, 27)],
                    poses=[[.05, 1, 3, 150, [0, 0, 1500], {"103": [0, 120, 1230]}],
                           [.15, 1, 4, 150, [0, 0, 1500], {"103": [0, 120, 1800]}]])
        replay(dict(exit_samples=[sample]), data)
        self.assertTrue(sample["replay"]["planned"])
        self.assertEqual(sample["first_loss"], .1)
        self.assertEqual(sample["replay"]["pose_age"], .05)

    def test_pinned_and_diablos_only(self):
        self.assertEqual(sha256((TOOLS/"greatbow_escape.py").read_bytes()).hexdigest(), CONTROLLER)
        with self.assertRaises(ValueError):
            instrument(b"wrong recorder")
        with self.assertRaises(ValueError):
            guild_recorder(None, 807, arm="Escape")
