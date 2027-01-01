"""The 3.6-second field trial must preserve contacts and its original control."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from audit_greatbow_draw import DRAW108, POWER, native_checks, timings


def report(image, ticks):
    slides = [dict(main_slide=hex(address), greatbow_contacts=[dict(power_per_contact=266)]*24)
              for address in (0x10000000, 0x11000000)]
    return dict(status="passed", native_instructions_executed=True, nso_sha256=image,
                slides=slides, tests=[f"{s['main_slide'][2:]}: {ticks}-tick lock" for s in slides])


class DrawTests(unittest.TestCase):
    def test_require_matching_power_and_verified_lock(self):
        with TemporaryDirectory() as folder:
            base, trial = Path(folder)/"control", Path(folder)/"trial"
            base.write_text(json.dumps(report(POWER, 144)))
            data = report(DRAW108, 108)
            trial.write_text(json.dumps(data))
            self.assertEqual(len(native_checks(base, trial)), 24)
            data["slides"][1]["greatbow_contacts"][0]["power_per_contact"] += 1
            trial.write_text(json.dumps(data))
            with self.assertRaisesRegex(ValueError, "damage"):
                native_checks(base, trial)
            trial.write_text(json.dumps(report(DRAW108, 144)))
            with self.assertRaisesRegex(ValueError, "boundary"):
                native_checks(base, trial)

    def test_separate_full_draw_from_release_and_interrupts(self):
        rows = [[0, [16, 2], 1, 0, [1]], [.9, [64, 4], 0, 0, [1]],
                [2, [16, 2], 1, 0, [2]], [2.8, [16, 2], 2, 0, [2]],
                [5.6, [16, 2], 3, 0, [2]], [5.7, [16, 0], 4, 0, [2]],
                [5.9, [16, 0], 4, 6, [2]]]
        self.assertEqual(timings(rows, True), dict(ready=[3.6], launched=[3.7]))
        rows[3][3] = 5
        with self.assertRaisesRegex(ValueError, "timeline"):
            timings(rows, True)
        self.assertEqual(timings(rows, False)["ready"], [3.6])

    def test_animation_passes_midpoint_once_and_keeps_fast_variants(self):
        for variant, pull in (("standard", 84), ("fast", 60), ("landing", 40)):
            ticks = []
            frame = 0
            while frame < 120:
                ticks.append(frame)
                if variant == "landing":
                    frame += 3
                else:
                    frame += 2 if variant == "fast" or frame % 10 < 6 else 1
            self.assertEqual(frame, 120)
            self.assertEqual(len(ticks), pull)
            self.assertEqual(ticks.count(60), 1)
            self.assertEqual(ticks[pull//2], 60)
