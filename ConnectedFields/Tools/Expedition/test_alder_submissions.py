import unittest
from alder_damage import Incomplete
from alder_submissions import compare


def seat(guest=False, submit=True):
    role, kind, tone, wire = ("guest", "confirmed", 1, "received") if guest else ("owner", "melee", 0, "sent")
    base = f"role {role} epoch 41 seq 1 target 0c1a000{tone} kind {kind} amount 2 tone {tone}"
    def event(name, age, shown, outside=0):
        return (f"[00:01:00.000] [alder-label] {name} {base} age {age:.6f} submitted {shown} "
                f"offscreen {outside} projection 0 no_camera 0")
    return ([f"[00:01:00.000] [field-hit] {wire} 1 amount 2", event("queued", -1, 0)]
            + ([event("submit", .03, 1)] if submit else [])
            + [event("expire", .97, int(submit), int(not submit))])


class TestSubmissions(unittest.TestCase):
    def test_different_views(self):
        result = compare(seat(), seat(True, False))
        self.assertEqual(result["both_submitted"], 0)
        self.assertEqual(result["guest"]["offscreen"], 1)
        self.assertEqual(result["guest"]["expired_without_submission"], 1)
        self.assertEqual(compare(seat(), seat(True))["both_submitted"], 1)

    def test_interleaving_and_missing_expiry(self):
        owner = seat()
        owner[1], owner[2] = owner[2], owner[1]
        result = compare(owner, seat(True)[:2])
        self.assertEqual(result["guest"]["unresolved"], 1)
        self.assertEqual(result["owner"]["submitted"], 1)

    def test_corrupt_events(self):
        guest = seat(True)
        for old, new in [("epoch 41","epoch 42"), ("confirmed","melee"), ("tone 1","tone 2"),
                         ("role guest","role owner"), ("0.970000","0.300000"), ("amount 2","amount 3")]:
            with self.subTest(old=old), self.assertRaises(Incomplete):
                compare(seat(), [line.replace(old,new) for line in guest])
        for bad in (guest + guest[-1:], guest[1:], guest[:2]+guest[-1:], guest[:1]+guest[2:]):
            with self.assertRaises(Incomplete):
                compare(seat(), bad)

    def test_closed_logs_only_count_the_quest_target(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from alder_submissions import analyze
        with TemporaryDirectory() as work:
            paths = [Path(work)/name for name in ("one", "two")]
            for i, path in enumerate(paths):
                def scale(target):
                    return f"[00:00:00.000] [hpscale] quest 10106, 2 hunter(s): monster {target}, HP x0.70"
                lines = [scale(0), scale(10000), *seat(bool(i)), "[00:01:12.000] [exit] code 0 (closed normally)"]
                path.write_text("\n".join(lines)+"\n")
            self.assertEqual(analyze(*paths)["records"], 1)
            for changed in (lines[:-1], [scale(0), *lines], lines[1:]):
                paths[1].write_text("\n".join(changed)+"\n")
                with self.assertRaises(Incomplete):
                    analyze(*paths)
