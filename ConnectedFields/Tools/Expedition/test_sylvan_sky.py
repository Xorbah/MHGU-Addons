"""Portable profile checks and optional read-only archived Verdant regressions."""
import json
import unittest

import numpy as np

import sylvan_sky as sky


class Profiles(unittest.TestCase):
    def test_high_tips_roll_down_and_keep_the_base(self):
        # Representative surveyed high points and anchors, in world units.
        checks = [
            (1,False,(-776,6585,-6263),2190,3500),
            (1,True,(57823.43,-363.5,-4415.87),-3545,-3380),
            (1,True,(29148,5008,-23098),500,3100),
            (1,True,(25469,3980,-18219),1750,2400),
            (8,False,(49014,2691,-10834),-460,300),
            (9,False,(58918,-1030,-2756),-4030,-3450),
            (9,False,(66340,-317,1206),-3550,-2300),
            (9,False,(70837.793,-884.481,4127.550),-3024,-2099),
        ]
        for room,ridge,(x,y,z),base,limit in checks:
            with self.subTest(room=room,x=x):
                points = np.array([(x,y,z),(x,base,z),(x,base-10,z),(x,y,z)])
                out = sky._height(room,points,ridge)
                self.assertGreater(out[0],base)
                self.assertLess(out[0],limit)
                self.assertEqual(out[3],out[0])
                np.testing.assert_array_equal(out[1:3],points[1:3,1])

    def test_falloff_and_unchanged_gap_between_cliffs(self):
        pts = np.array([(63750,500,0),(50000,3000,0),(68000,-4100,1470)])
        np.testing.assert_array_equal(sky._height(9,pts),pts[:,1])
        for room in sky.ROOMS:
            with self.assertRaises(ValueError):
                sky.patch(b"unapproved","night",room)
        for room,key in ((5,"night"),(1,"other")):
            with self.assertRaises(ValueError):
                sky.patch(b"",key,room)

    def test_reject_inverted_or_degenerate_face(self):
        tri = np.array([[[0.,0.,0.],[1.,0.,0.],[0.,1.,0.]]])
        for height in (-1.,0.):
            new = tri.copy()
            new[0,2,1] = height
            with self.assertRaises(ValueError):
                sky._inspect(tri,new)


# Measured night eye and aim pairs from the stage and final camera runs.
# Test opaque terrain only. The A05 tree and sky dome are not ridge surfaces.
_VIEWS = (
    ("EightLeft wall", [50697.141,-3562.888,-6361.960], [51175.453,-3558.801,-6255.659],
     (1,), 280,423, 25.,3.),
    ("EightLeft spire", [50697.141,-3562.888,-6361.960], [51175.453,-3558.801,-6255.659],
     (1,9), 463,531, 130.,19.),
    ("Pass1EightLeft far tip", [50691.191,-3559.365,-6330.437], [51175.453,-3558.801,-6255.659],
     (1,9), 527,546, 0.,2.),
    ("FiveBank", [36950.531,716.860,-11893.929], [37262.816,719.231,-11756.674],
     (1,8), 65,245, 85.,1.),
    ("UpperSix", [19861.854,411.029,-19624.627], [19463.900,326.239,-19351.600],
     (1,), 373,442, 55.,3.),
    ("WestSix main tip", [6034.092,76.847,-14012.113], [6467.200,-7.479,-14225.200],
     (1,5), 417,445, 9.,4.),
    ("WestSix east bank", [6034.092,76.847,-14012.113], [6467.200,-7.479,-14225.200],
     (1,), 487,538, 7.,2.),
)


def _silhouette(tri,eye,goal,x):
    """Topmost edge of a front-facing rock triangle crossing each pixel column."""
    f = np.subtract(goal,eye)
    f /= np.linalg.norm(f)
    r = np.cross(f,[0.,1.,0.])
    r /= np.linalg.norm(r)
    u = np.cross(r,f)
    scale = 216/np.tan(np.deg2rad(25))
    w = tri-eye
    n = np.cross(w[:,1]-w[:,0],w[:,2]-w[:,0])
    w = w[((w@f).min(1)>18)&((n*w[:,0]).sum(1)<0)]
    depth = w@f
    xy = np.stack([384+scale*(w@r)/depth,216-scale*(w@u)/depth],axis=2)
    a,b = xy.reshape(-1,2),np.roll(xy,1,axis=1).reshape(-1,2)
    ok = ((np.minimum(a[:,0],b[:,0])<=x.max())&(np.maximum(a[:,0],b[:,0])>=x.min())
          &(np.minimum(a[:,1],b[:,1])<300))
    a,b = a[ok],b[ok]
    with np.errstate(divide="ignore",invalid="ignore"):
        t = (x-a[:,0,None])/(b[:,0,None]-a[:,0,None])
        return np.where((t>=0)&(t<=1),a[:,1,None]+t*(b[:,1,None]-a[:,1,None]),np.inf).min(0)


class ArchivedStages(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            import field
            from test_verdant_sky import read_mod
        except (ModuleNotFoundError,FileNotFoundError) as exc:
            raise unittest.SkipTest(f"Requires local model tools: {exc}") from exc
        cls.field = field
        cls.results = {}
        for key in ("day","night","sync"):
            light = "d" if key=="day" else "n"
            root = field.ROOT/("verdant-stage-"+key)
            path = root/f"mods/Connected Frontier/romfs/nativeNX/arc/stage/m01{light}/a01.arc"
            if not path.is_file():
                raise unittest.SkipTest("Requires final Verdant stage copies")
            for room in sky.ROOMS:
                source = read_mod(path,room,light)
                result,stats = sky.patch(source,key,room)
                json.dumps(stats,allow_nan=False)
                cls.results[key,room] = source,result,stats
            if key=="night":
                cls.tree = read_mod(path,5,light)

    def test_mesh_identity_and_original_lighting(self):
        from canopy_sightlines import strip_faces
        for (key,room),(old,new,stats) in self.results.items():
            a,b = self.field.mod.parse(old),self.field.mod.parse(new)
            self.assertEqual(a["ib"],b["ib"])
            self.assertEqual(a["mesh_list"],b["mesh_list"])
            self.assertEqual(stats["opposite_pairs"],196 if room==1 else 0)
            with self.assertRaises(ValueError):
                sky.patch(new,key,room)
            if room==1:
                index = 63 if key=="day" else 72
                np.testing.assert_array_equal(strip_faces(a,a["mesh_list"][index]),
                                              strip_faces(b,b["mesh_list"][index]))
            for text,changes in stats["panels"].items():
                if changes["generated"]:
                    continue
                q = a["mesh_list"][int(text)]
                start = q["streamOff"]+q["stride"]*q["vertexStart"]
                def records(m):
                    return np.frombuffer(m["vb"],"u1",q["numVertices"]*q["stride"],start).reshape(-1,q["stride"])
                # Native streams differ. Only the second float can change.
                np.testing.assert_array_equal(records(a)[:,8:],records(b)[:,8:])

    def test_recorded_silhouettes(self):
        from canopy_sightlines import strip_faces
        panels = {}
        for room in (*sky.ROOMS,5):
            panels[room] = []
            pair = (self.tree,self.tree) if room==5 else self.results["night",room][:2]
            for blob in pair:
                m = self.field.mod.parse(blob)
                parts = [strip_faces(m,q) for i,q in enumerate(m["mesh_list"])
                         if not q["alpha"] and (room!=1 or i in (48,112,113,114,115))
                         and (room!=5 or i!=35)]
                panels[room].append(np.concatenate(parts)+self.field.origins[room])
        for name,eye,goal,rooms,start,end,minimum,limit in _VIEWS:
            with self.subTest(view=name):
                x = np.arange(start,end)+.5
                before,after = [_silhouette(np.concatenate([panels[k][j] for k in rooms]),eye,goal,x)
                                for j in (0,1)]
                self.assertTrue(np.isfinite(after).all())
                self.assertGreater(abs(np.diff(before)).max(),minimum)
                self.assertLess(abs(np.diff(after)).max(),limit)
                if name=="Pass1EightLeft far tip":
                    self.assertGreater(after[540-start],174)


if __name__=="__main__":
    unittest.main()
