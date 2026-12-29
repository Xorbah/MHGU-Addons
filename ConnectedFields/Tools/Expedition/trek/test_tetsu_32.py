"""Offline 303 controls. The optional terrain test uses TREK_COLLISION."""
import os
import unittest

import tetsu_32 as t


class Controls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = (t.HERE/"tetsu_32.csv").read_text(encoding="ascii")
        cls.rows = cls.text.splitlines()

    def test_both_natural_turns(self):
        runs = t.controls(self.text)
        self.assertEqual([len(rows) for rows in runs.values()],[284,299])
        self.assertEqual([r[-1][0] for r in runs.values()],[3460,6038])
        for rows in runs.values():
            self.assertEqual(rows[-1][1], 0x1d02)
            self.assertLess(t.math.dist(rows[-1][3],t.TURN_POINT),45.)
            self.assertGreater(t.math.dist(rows[0][3],rows[-1][3]),9500.)

    def test_reject_incomplete_reordered_and_duplicate(self):
        rows = self.rows
        for bad in (rows[:-1], rows[:100]+rows[101:], rows[:8]+rows[7:8]+rows[8:],
                    rows[:10]+rows[11:12]+rows[10:11]+rows[12:]):
            with self.assertRaises(ValueError):
                t.controls("\n".join(bad))

    def test_reject_mistaken_room_hp_action_pose_or_heading(self):
        for field,value in (("monsterRoom","3"),("monsterHP","0"),("act","3335"),
                            ("monsterX","nan"),("monsterZ","0"),("qy","4")):
            with self.subTest(field=field):
                rows=self.rows.copy()
                parts=rows[100].split(",")
                parts[rows[0].split(",").index(field)]=value
                rows[100]=",".join(parts)
                with self.assertRaises(ValueError):
                    t.controls("\n".join(rows))

    def test_no_assumed_template_when_missing(self):
        self.assertEqual(t.inspect_assets(None,None),
                         dict(spawn_record_checked=False,body_template_checked=False))

    def test_fixture_identity(self):
        self.assertEqual(t.sha256(self.text.encode()).hexdigest(), t.TELEMETRY_SHA256)
        with self.assertRaisesRegex(ValueError, "Changed controls"):
            t.analyze(None,None,None,self.text+"\n")

    @unittest.skipUnless(os.environ.get("TREK_COLLISION"), "Provide the local merged collision")
    def test_checked_reference_and_native_runs(self):
        for name in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS"):
            os.environ[name]="1"
        import numpy as np
        import travel_floor as tf
        floor = tf.FloorRoutes()
        stats, header = t.analyze(floor,tf,np,self.text)
        self.assertEqual(header.count("static const TravelPoint travel_32[]"),1)
        self.assertNotIn("travel_23",header)
        summary = stats["reference"]
        self.assertEqual(summary["points"],263)
        self.assertEqual(summary["unsupported"],0.)
        self.assertLess(summary["max_grade"],.24)
        self.assertEqual(summary["wall_prism_contacts"],
                         dict(root_400=0,projected_300=0,projected_400=8))
        for run in stats["controls"].values():
            self.assertLess(run["largest_sample_floor_error"],.11)
            self.assertEqual(run["xz_holes"],0)
            self.assertEqual(run["center_wall_hits"],0)
            self.assertEqual(len(run["height_chord_exceptions"]),1)
            self.assertGreater(run["height_chord_exceptions"][0]["rise"],43.)
        # Prove failed geometry cannot produce an export.
        class MissingDeck:
            def heights(self,x,z):
                return [] if z == 8270 else floor.heights(x,z)
        with self.assertRaisesRegex(ValueError,"Unsupported rim"):
            t.generate(MissingDeck(),tf,np)
        class Unsafe:
            heights = floor.heights
            def audit(self,xyz):
                return {"ok":False,"issues":["wall"]}
        with self.assertRaisesRegex(ValueError,"wall"):
            t.generate(Unsafe(),tf,np)


if __name__=="__main__":
    unittest.main()
