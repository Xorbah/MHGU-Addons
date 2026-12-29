"""Check label and draw evidence without archived game data."""
from unittest import TestCase
from birch_draws import measure


def inputs():
    stamp = "[11:22:33.444] "
    header = stamp+"[hpscale] quest 10106, 2 hunter(s): monster 0, HP x0.70"
    return [
        [stamp+"[replica] publisher ready", header,
         stamp+"[glide] 84 16.0 21 34 15.990 40 0 0 33 42 -1 0 0 0 33 42 -1",
         stamp+"[birch-floor] unchanged epoch 21 actor 0c100200 amount 1 kind melee age 0.102025 ambiguous 0"],
        [stamp+"[replica] follower ready", header,
         stamp+"[birch-chart] frame 98 sample 34 packet 4 receipt 18 native_hp 42 owner_hp 40 old_gap 38.00 new_gap 1.00",
         stamp+"[glide] 98 16.01 21 34 15.990 42 4 1 32 42 -1 70 42 -1 33 42 -1"]]


class BirchEvidence(TestCase):
    def test_measured_display(self):
        r = measure(*inputs())
        self.assertEqual((r["owner_draw_exact"], r["chart_count"]), (1, 1))
        self.assertEqual(r["decisions"], {"unchanged": 1})

    def test_dont_infer_a_missing_publication(self):
        a, b = inputs()
        a[2] = a[2].replace("21 34", "21 33")
        self.assertEqual(measure(a, b)["owner_draw_exact"], 0)

    def test_invalid_and_reused_grants(self):
        a, b = inputs()
        for one, two in [("packet 4", "packet 3"), ("21 34", "25 34"),
                         ("42 4 1", "42 4 0"), ("old_gap 38", "old_gap 39"),
                         ("70 42", "74 42"), ("owner_hp 40", "owner_hp 43"),
                         ("[replica] follower", "[replica] publisher")]:
            with self.subTest(change=one), self.assertRaises(ValueError):
                measure(a, [s.replace(one,two) for s in b])
        for bad in [b+[b[2]], b[:-1], b+[b[-1]]]:
            with self.assertRaises(ValueError):
                measure(a, bad)
