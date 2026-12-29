"""Synthetic guest correction evidence, including absent and conflicting draws."""
import tempfile
import unittest
from pathlib import Path
from stride_audit import measure


class Strides(unittest.TestCase):
    def audit(self, *extra, kind="trek-limit", start=True, to=156, ep=1, tick=9):
        mode, done = ("reset", "accepted") if kind == "trek-start" else ("game", "committed")
        def draw(f, e, t, z):
            return f"[t] [glide] {f} 0 {e} {t} 0 90 0 1 0 0 {z} 4 5 6 77 88 99"
        rows = [draw(6, 1, 8, 0)] if start else []
        event = "rollback 1235.10 advanced 156.00 residual 85.26" if kind == "trek-lag" else (
            f"{mode} 1.0 proposed 189 {done} 156")
        rows += [f"[t] [{kind}] f 7 tick 9 serial 123 {event}", draw(7, ep, tick, to), *extra]
        with tempfile.TemporaryDirectory() as folder:
            f = Path(folder)/"guest.txt"
            f.write_text("\n".join(rows))
            return measure(f)

    def test_late_origin_requires_a_real_draw(self):
        ok = self.audit("[t] [trek-lag-arm] f 6", "[t] [trek-lag-check] f 7", kind="trek-lag")
        self.assertEqual((ok["events"], ok["confirmed"]), (1, 1))
        self.assertEqual(ok["steps"][0]["residual"], 85.26)
        self.assertEqual(ok["steps"][0]["committed"], 156)
        for args in ({"start": False}, {"to": 85.26}, {"ep": 3}, {"to": 162}):
            self.assertEqual(self.audit(kind="trek-lag", **args)["confirmed"], 0)

    def test_late_origin_refuses_invalid_or_conflicting_events(self):
        for suffix in ("rollback 1235 advanced 200 residual 12", "rollback 460 advanced 130 residual nan",
                       "rollback 600 advanced 128 residual 102", "rollback 320 advanced 150"):
            with self.assertRaises(ValueError):
                self.audit("[t] [trek-lag] f 11 tick 12 serial 123 " + suffix)
        with self.assertRaises(ValueError):
            self.audit("[t] [trek-lag] f 7 tick 9 serial 123 rollback 640 advanced 141 residual 14")

    def test_bank_bridge_matches_actor_with_frozen_publication(self):
        rise = "[t] [trek-rise] f 7 tick 29 serial 120 under 15 native 155 previous 156 at 0 0 156"
        ok = self.audit(rise, tick=8)["bank_corrections"]
        self.assertTrue(ok[0]["matched"])
        for kw in ({"ep": 0}, {"to": 155}, {"start": False}):
            self.assertFalse(self.audit(rise, **kw)["bank_corrections"][0]["matched"])
        with self.assertRaises(ValueError):
            self.audit(rise.replace("native 155", "native 161"))
        with self.assertRaises(ValueError):
            self.audit(rise, rise)

    def test_kinds_and_native_xyz(self):
        for tag in ("trek-limit", "trek-start", "trek-first"):
            self.assertEqual(self.audit(kind=tag, tick=10)["confirmed"], 1)

    def test_prefix_is_measured_independently_of_the_blend(self):
        line = "[t] [trek-sweep] f 7 tick 9 serial 123 native 178.78 prefix 156.00"
        ok = self.audit(line)
        self.assertEqual(ok["confirmed"], 1)
        self.assertTrue(ok["native_sweeps"][0]["within_limit"])
        for kwargs in ({"to":171}, {"start":False}, {"ep":9}):
            self.assertFalse(self.audit(line, **kwargs)["native_sweeps"][0]["within_limit"])
        for bad in (line.replace("178.78","150"), line.replace("178.78","nan"), line[:-9]):
            with self.assertRaises(ValueError):
                self.audit(bad)
        with self.assertRaises(ValueError):
            self.audit(line, line)

    def test_missing_and_out_of_epoch(self):
        for kwargs in ({"start":False}, {"ep":2}, {"tick":8}, {"tick":12}):
            self.assertEqual(self.audit(**kwargs)["missing"], 1)

    def test_bad_and_ambiguous_evidence(self):
        self.assertEqual(self.audit(to=178)["over_160"], 1)
        self.assertEqual(self.audit(to=178)["confirmed"], 0)
        self.assertEqual(self.audit("[t] [glide] 7 0 1 9 0 90 0 1 0 0 156 4 5 6 7 8 9")["missing"], 1)
        with self.assertRaises(ValueError):
            self.audit("[t] [trek-limit] f 7")


if __name__ == "__main__":
    unittest.main()
