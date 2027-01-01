"""The calibrated test hunter changes only the final R hold schedule."""
from hashlib import sha256
from pathlib import Path
import sys
import unittest

TOOLS = Path(__file__).resolve().parents[1] / "tools"
sys.path.insert(0, str(TOOLS))
from audit_greatbow_release108 import annotate, check_renewals
from greatbow_escape import EscapeHunter
from greatbow_guild_recorder import guild_recorder
from greatbow_release108 import ReleaseHunter, hold_frames, ticks_left
from greatbow_release108_recorder import CONTROLLER, instrument


class ReleaseTests(unittest.TestCase):
    def test_plant_and_every_pull_marker(self):
        remaining = [ticks_left(1, tick) for tick in range(24)]
        marker = 0
        while marker < 120:
            remaining.append(ticks_left(2, marker))
            marker += 2 if marker % 10 < 6 else 1
        self.assertEqual(remaining, list(range(108, 0, -1)))
        self.assertEqual([hold_frames(x) for x in (108, 11, 4, 3, 2, 1, 0)], [14, 14, 7, 6, 5, 0, 0])

    def test_ordinary_draw_only_and_no_rearming(self):
        for phase, number, alive in [(0, 1, True), (3, 1, True), (4, 1, True),
                                     (2, 1, False), (2, 2, True)]:
            h = ReleaseHunter(1002)
            self.assertFalse(h.hold(.1, 1, 0, 1))
            h.armed_at = .1
            self.assertFalse(h.hold(.3, 1, 0, 1))
            self.assertEqual(h.hold(.5, 1, 6, 1), ("R 14",))
            self.assertFalse(h.hold(.51, 1, 6, 1))
            self.assertFalse(h.hold(.8, phase, 8, number, alive))
            self.assertFalse(h.hold(1.1, 2, 12, 1))
            self.assertEqual(len(h.renewals), 1)
        h.armed_at = 1
        self.assertFalse(h.hold(2.3, 1, 0, 2))
        self.assertFalse(h.hold(2.6, 2, 0, 2))

    def test_poll_and_overlapping_expiry_on_ideal_frame_clocks(self):
        # Model one frame of delivery latency and independent press expiries.
        for fps in (30, 40, 50, 60):
            h = ReleaseHunter(1002)
            h.armed_at = 0
            expiry = 72
            for frame in range(108 * fps // 30):
                tick = frame * 30 // fps
                self.assertGreaterEqual(expiry, frame)
                phase = 1 if tick < 24 else 2
                group, offset = divmod(tick-24, 7)
                marker = tick if phase == 1 else group*10 + (0, 2, 4, 6, 7, 8, 9)[offset]
                cmd = h.hold(frame/fps, phase, marker, 1)
                if cmd:
                    expiry = max(expiry, frame+1+int(cmd[0].split()[1]))
            self.assertIn(expiry*30//fps - 108, range(7))

    def test_validate_command_and_exclude_arts(self):
        data = dict(renewals=[[3.5, 1, 2, 118, 2, 5]], inputs=[[3.5, "R 5"]])
        self.assertEqual(check_renewals(data), 1)
        data["inputs"][0][1] = "R 6"
        with self.assertRaisesRegex(ValueError, "inputs"):
            check_renewals(data)
        data["renewals"][0][-1] = 6
        with self.assertRaisesRegex(ValueError, "renewal"):
            check_renewals(data)
        def sample(draw, phase, tick, arts):
            return [0, [], phase, tick, [draw]] + [None]*24 + [[arts, 0, 0, 0, 0, 0]]
        rows = [sample(1, 1, 0, 0), sample(1, 3, 6, 0), sample(2, 3, 7, 0),
                sample(3, 4, 1, 0), sample(4, 4, 1, 1)]
        run = dict(ordinary=3, precision=1, art_samples=1,
                   exit_samples=[dict(draw=i, motion_value=v) for i, v in enumerate((195, 190, 190, 130), 1)])
        shots = annotate(run, rows)["exit_samples"]
        self.assertEqual([s["release_type"] for s in shots], ["precision", "late", "unresolved", "art"])

    def test_controller_and_recorder_scope(self):
        self.assertEqual(sha256((TOOLS/"greatbow_release108.py").read_bytes()).hexdigest(), CONTROLLER)
        for name in ("play", "after_shot", "evade", "observe", "prioritize"):
            self.assertIs(getattr(ReleaseHunter, name), getattr(EscapeHunter, name))
        with self.assertRaisesRegex(ValueError, "Diablos"):
            guild_recorder(None, 1006, arm="Release108")
        with self.assertRaisesRegex(ValueError, "Escape recorder"):
            instrument(b"unrecognized")
