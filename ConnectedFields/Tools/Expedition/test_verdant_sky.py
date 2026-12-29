"""Offline Canopy regressions for Ridge37/78. No game launch or file writes."""
from hashlib import sha256
import struct
import unittest
import zlib

import numpy as np

import verdant_sky as sky


def read_mod(path, room, light):
    # Read just one model from the archive without expanding any textures.
    with path.open("rb") as f:
        count = struct.unpack_from("<H", f.read(12), 6)[0]
        for _ in range(count):
            name, tag, size, _, offset = struct.unpack("<64s4I", f.read(80))
            if tag == 0x58a15856 and name.rstrip(b"\0").endswith(f"m01a{room:02}{light}".encode()):
                f.seek(offset)
                return zlib.decompress(f.read(size))
    raise ValueError(f"Missing A{room:02} model")


# Recorded eye and aim point in the FieldNight and FieldSync reports.
CAMS = {
    ("night",3): ([32436.0293,-139.8605,21889.6191], [32907.,-224.6035,21995.]),
    ("night",8): ([48998.15625,-3206.2988,-10061.97266], [48589.,-3290.81055,-10318.]),
    ("sync",3): ([32435.959,-139.8605,21889.93555], [32907.,-224.6035,21995.]),
    ("sync",8): ([48998.32813,-3206.4829,-10062.19141], [48589.,-3290.80957,-10318.]),
}


def target_rays(room, yaw, eye, goal):
    # Night has a measured camera. +22.1 degrees is the estimated day yaw
    # from the day captures (the day script recorded only stick commands).
    measured = {3: [(267,5),(269,11),(551,105),(566,117),(619,4),(641,4)],
                8: [(314,8),(320,29),(306,80),(557,54),(557,76)]}
    rotated = {3: [(421,8),(447,20),(466,17),(468,5),(402,116),(416,131),(425,139),(428,145)],
               8: [(504,154),(520,163),(552,155),(555,162),(541,166),(397,36),(397,87)]}
    pixels = (rotated if yaw else measured)[room]
    forward = (goal-eye) / np.linalg.norm(goal-eye)
    angle = np.arctan2(forward[2],forward[0]) + np.deg2rad(yaw)
    r = np.hypot(forward[0],forward[2])
    forward = np.array([r*np.cos(angle),forward[1],r*np.sin(angle)])
    right = np.array([-np.sin(angle),0.,np.cos(angle)])
    up = np.cross(right,forward)
    x,y = (np.array(pixels)+.5).T
    directions = forward + ((x-384)[:,None]*right + (216-y)[:,None]*up)*np.tan(np.deg2rad(25))/216
    return np.broadcast_to(goal-np.linalg.norm(goal-eye)*forward,directions.shape), directions


def depths(model, room, eyes, rays):
    """Nearest front-facing opaque terrain per ray, excluding decorative layers."""
    from field import origins
    from canopy_sightlines import strip_faces
    from cairn_root import intersections
    result = np.full(len(eyes),np.inf)
    for q in model["mesh_list"]:
        if q["alpha"]:
            continue
        t = strip_faces(model,q)+origins[room]
        if not len(t):
            continue
        # Only consider triangles intersecting the bounding prism of these rays.
        ends = eyes+12000*rays
        lo = np.minimum(eyes.min(0),ends.min(0))
        hi = np.maximum(eyes.max(0),ends.max(0))
        t = t[((t.max(1)>=lo)&(t.min(1)<=hi)).all(1)]
        if not len(t):
            continue
        d,front = intersections(t,eyes,rays,16,12000)
        result = np.minimum(result,np.where(front,d,np.inf).min(0))
    return result


class GuardTests(unittest.TestCase):
    def test_invalid_targets(self):
        for key, room in (("day",3), ("sync",8), ("bad",3), ("night",1)):
            with self.assertRaises(ValueError):
                sky.patch(b"unknown",key,room)


class CanopySky(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            from field import ROOT, mod
        except (FileNotFoundError, ModuleNotFoundError) as exc:
            raise unittest.SkipTest(f"Local model support unavailable: {exc}") from exc
        cls.mod = mod
        cls.results = {}
        cls.paths = {}
        for key in ("day","night","sync"):
            light = "d" if key == "day" else "n"
            path = ROOT/f"canopy-field-{key}"/"mods/Connected Frontier/romfs/nativeNX"/f"arc/stage/m01{light}/a01.arc"
            if not path.is_file():
                raise unittest.SkipTest("Requires archived Canopy stages")
            cls.paths[key] = (path,light)
            for room in (3,8):
                src = read_mod(path,room,light)
                dst,report = sky.patch(src,key,room)
                cls.results[key,room] = src,dst,report

    def test_exact_deltas_and_preserved_old_repairs(self):
        pins = {
            ("day",3): "905b00edd7372c40ed5c35f589c577884a2ec9da250efc9150eb824f7e89e3cc",
            ("day",8): "0a43efa35a336eacd00b042ee6ec2cdcdd57b1b7bf44d57bd782e27ff5fb9140",
            ("night",3): "c3ed56d4fd5bdd936471743c6920024bdd061cc6cef214eab6a0b0f7febc7b66",
            ("night",8): "7384eea75903eac79a3900828fc71c2567eea6e64ad51ed0361e947862567b21",
        }
        for (key,room),(src,dst,report) in self.results.items():
            light = "night" if key == "sync" else key
            self.assertEqual(sha256(dst).hexdigest(),pins[light,room])
            self.assertEqual(report["removed_faces"],17 if room == 3 else 15)
            self.assertEqual(report["changed_bytes"],15 if room == 8 and key != "day" else 17)
            with self.assertRaises(ValueError):
                sky.patch(dst,key,room)
            with self.assertRaises(ValueError):
                sky.patch(src,key,11-room)
            if room == 3:
                model = self.mod.parse(dst)
                for slot,ids in ((3,[297,*range(371,378),745,781]),(21,[70])):
                    q = model["mesh_list"][slot]
                    idx = np.frombuffer(model["ib"],"<u2",q["numIndices"],2*q["indexStart"])
                    for j in ids:
                        self.assertEqual(idx[j*4],idx[j*4+1])

    def test_sky_and_opaque_backing(self):
        for key,(path,light) in self.paths.items():
            backing = self.mod.parse(read_mod(path,1,light))
            for room in (3,8):
                src,dst,_ = self.results[key,room]
                eye,goal = CAMS["sync" if key == "sync" else "night",room]
                for yaw in (0,22.1):
                    with self.subTest(key=key,room=room,yaw=yaw):
                        rays = target_rays(room,yaw,np.array(eye),np.array(goal))
                        before = depths(self.mod.parse(src),room,*rays)
                        after = depths(self.mod.parse(dst),room,*rays)
                        wall = depths(backing,1,*rays)
                        # Every probe first touches the diagnosed remnant.
                        self.assertTrue(np.all(np.isfinite(before) & (before < wall)))
                        # Only the upper rim of Ridge37 opens onto the sky.
                        sky_ids = [] if room == 8 else ([0,1,2,3] if yaw else [0,1,4,5])
                        self.assertEqual(np.flatnonzero(np.isinf(wall)).tolist(),sky_ids)
                        self.assertTrue(np.all(np.isinf(after[sky_ids])))
                        keep = np.isfinite(wall)
                        self.assertTrue(np.all(wall[keep] < after[keep]))


if __name__ == "__main__":
    unittest.main()
