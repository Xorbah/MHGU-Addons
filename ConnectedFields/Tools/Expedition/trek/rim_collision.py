"""Reshape two west shoulder faces on the pinned Trek 13 sync collision.

Use alongside trek_collision.py. Both the ground and shell change together.
This is an offline geometry producer. It does not modify combat actions.
"""
import argparse
from collections import Counter
import copy
import json
import math
from pathlib import Path
import struct
import sys

import numpy as np

import chase_floor as c
import trek_collision as tc
from trek_collision import digest, require

SOURCE = "2a085f768bea96e6069bfacdbd8362ff9a658afd428a42792dfac56959f93aa6"
GROUND = "76c7ddfa3c2777be3b6e217c9a265fbf44e67bdd7765bfaab6d3598eac2b51dd"
SHAPE = "0c507955f43ffd93dfed7891829b056e7200f42b7aa646510d6ecc07de860214"
SLOTS = (22805, 22806, 22810, 22811, 22812, 22813)
DECK = ((1618,1617,1589), (1618,1635,1617), (1637,1635,1618),
        (1637,1656,1635), (1660,1656,1637))

# Observed native [glide] draws, independently of the corrected map marker.
# Exclude the airborne draw (host 39647, guest 40772) from grounded metrics.
IRIS = {
    "host_39643": ((10371.57,38.99,3044.11), (10477.83,39.56,3061.06),
                   (10583.93,45.50,3077.99), (10689.74,55.46,3094.87)),
    "guest_40769": ((10466.14,39.55,3059.20), (10582.78,44.96,3077.81),
                    (10688.88,50.90,3094.73)),
    "return_39569": ((10808.51,113.47,3112.42), (10701.33,101.11,3095.57),
                     (10629.89,99.33,3084.35), (10550.58,78.09,3071.88),
                     (10479.28,46.71,3060.67), (10408.20,39.97,3049.50)),
    "walk_46133": ((10476.34,49.28,3113.40), (10497.82,58.55,3114.23),
                   (10542.45,77.72,3114.84), (10564.09,87.04,3115.30),
                   (10585.40,96.20,3115.64), (10606.66,105.33,3115.89),
                   (10627.92,107.45,3116.08), (10649.23,107.76,3118.54),
                   (10698.51,107.47,3120.37), (10733.40,107.89,3124.08)),
    "guest_47442": ((10614.90,79.49,3120.66),),
}


def _read(source):
    import arcpack, sbc
    require(__debug__, "Run without -O")
    raw = Path(source).read_bytes()
    require(digest(raw) == SOURCE, "Expected original Trek 13 m01.arc")
    version, rows = arcpack.read(raw)
    require(version == 17 and len(rows) == 528 and
            rows[1][:2] == (tc.GROUND, sbc.T_SBC) and
            rows[25][:2] == (tc.GROUND + "-shell", sbc.T_SBC) and
            rows[1][2] == rows[25][2] and digest(rows[1][2]) == GROUND,
            "Unexpected original ground and shell")
    g = sbc.parse(rows[1][2])
    require(g["nA"] == g["nB"] == 22810 and g["nC"] == 15450 and
            len(g["parts"]) == len(g["grids"]) == g["bvh"]["nodes"] == 1 and
            g["parts"][0]["pairs"] == (0,22810,0,22810,0,15450), "Unexpected original tables")
    return raw, rows, g


def _geometry(g, t):
    # Reconstruct the earlier producer's export from the pinned local file.
    # All original vertices remain in the Trek 13 buffer, including the deck.
    xyz = np.frombuffer(g["verts"], "<f4").reshape(-1,4)[:,:3].astype(float)
    ground = {str(i): t[i] for i in (2610,2612,2984,2989,3016,3404,3418,3493)}
    for i, indices in zip(c.DECK, DECK):
        ground[str(i)] = xyz[list(indices)].tolist()
    retained = [t[i] for i in c.DECK] + t[22755:22774]
    shoulder = t[22774:22780]
    a, e, corner = shoulder[1]
    d = shoulder[2][2]
    u, v = (10515.,57.,3075.), (10650.,72.,3085.)
    shoulder[1:3] = [(a,v,corner), (d,corner,u)]
    shoulder.extend([(d,u,e), (e,u,v), (e,v,a), (corner,v,u)])
    result = dict(shoulder=shoulder, retained=retained, ground=ground)
    require(digest(json.dumps(result, sort_keys=True, separators=(",", ":"),
                              allow_nan=False).encode("ascii")) == SHAPE, "Unexpected geometry")
    return result


def geometry(source):
    """Common collision and visible mesh positions, derived from Trek 13."""
    g = _read(source)[2]
    return _geometry(g, tc._surface(g))


def _replace(g, shape):
    import sbc
    vv, tt, pp = map(bytearray, (g["verts"],g["tris"],g["polys"]))
    ids = {bytes(vv[i:i+12]): i//16 for i in range(0,len(vv),16)}
    def index(p):
        key = struct.pack("<3f", *p)
        if key not in ids:
            ids[key] = len(vv)//16
            vv.extend(key + bytes(4))
        return ids[key]
    attr = {g["tris"][i*32+18:i*32+32] for i in SLOTS[:2]}
    require(len(attr) == 1, "Distinct source masks")
    tail = attr.pop()
    require(struct.unpack_from("<H",tail)[0] == 18, "Unexpected collision material")
    for i, j in zip(SLOTS, (1,2,6,7,8,9)):
        tri = shape["shoulder"][j]
        a, b, d = np.asarray(tri, float)
        n = np.cross(b-a, d-a)
        require(n[1] > 1 and math.hypot(n[0],n[2]) < .45*n[1], "Unsafe shoulder face")
        n /= np.linalg.norm(n)
        record = struct.pack("<3f3H", *n, *map(index,tri)) + tail
        if i == len(tt)//32:
            pp.extend(struct.pack("<5H", i,65535,65535,65535,18))
        tt[32*i:32*i+32] = record
    new = copy.deepcopy(g)
    require((len(tt)//32, len(pp)//10, len(vv)//16) == (22814,22814,15452), "New buffer sizes")
    new.update(tris=bytes(tt), polys=bytes(pp), verts=bytes(vv), nA=22814, nB=22814, nC=15452)
    new["parts"][0]["pairs"] = (0,22814,0,22814,0,15452)
    new["aabb"] = sbc.build_aabbs(new)
    grid = g["grids"][0]
    new["grids"] = [sbc.build_grid(new,0,grid["nx"],grid["nz"])]
    return sbc.write_gu(new)


def build(source, output):
    output = Path(output)
    require(Path(source).resolve() != output.resolve(), "Use a separate output")
    raw, rows, g = _read(source)
    shape = _geometry(g, tc._surface(g))
    data = tc._container(raw, _replace(g, shape))
    output.parent.mkdir(parents=True, exist_ok=True)
    if not output.exists():
        with output.open("xb") as f:
            f.write(data)
    require(output.read_bytes() == data, "Refusing to overwrite a different archive")
    return verify(source, output)


def _outline(faces):
    edges = Counter((f[i-1],f[i]) for f in faces for i in range(3))
    require(max(edges.values()) == 1, "Duplicate oriented edge")
    return {(a,b) for a,b in edges if not edges[b,a]}


def _track(faces, samples):
    def support(p):
        heights = c.heights(faces,p[0],p[2])
        require(heights and heights[-1]-heights[0] <= .002, "Missing or ambiguous support")
        return heights[-1]
    h = [support(p) for p in samples]
    swept = [support(c.blend(a,b,i/160)) for a,b in zip(samples,samples[1:]) for i in range(160)]
    swept.append(h[-1])
    steps = lambda values: round(max((abs(x-y) for x,y in zip(values,values[1:])),default=0.),5)
    return dict(support=h, max_step=steps(h), swept_samples=len(swept), max_substep=steps(swept),
                recorded_y_below_floor=[round(y-p[1],5) for y,p in zip(h,samples)])


def _proof(t, updated, shape):
    old = t[22774:]
    new = updated[22774:]
    changed = new[1:3] + new[6:]
    grades = [math.hypot(*c.plane(f)[:2]) for f in changed]
    require(len(changed)==6 and all(c.area(*f)>1 for f in changed) and max(grades)<.45 and
            _outline(old[1:3])==_outline(changed) and
            abs(sum(c.area(*f) for f in old[1:3])-sum(c.area(*f) for f in changed))<.001,
            "West footprint, boundary or slope changed outside limits")
    # Recheck the complete original occupied deck, not just the new triangles.
    deck = {int(k):face for k,face in shape["ground"].items()}
    room = [q for i,q in enumerate(t[:22755]) if i not in c.DECK and
            max(p[0] for p in q)>=10250 and min(p[0] for p in q)<=11200 and
            max(p[2] for p in q)>=2260 and min(p[2] for p in q)<=3350]
    checks = c.controls(deck,room+[deck[i] for i in c.DECK],shape["retained"],new,room)
    base = room+shape["retained"]
    before, now = base+old, base+new
    chase = _track(now,c.OBSERVED)
    require(chase == _track(before,c.OBSERVED) and chase["max_step"] == 4.29389 and
            chase["max_substep"] < .04, "Lost the verified chase line")
    tracks = {name:dict(before=_track(before,pts),after=_track(now,pts)) for name,pts in IRIS.items()}
    for name,limit in (("host_39643",21),("guest_40769",24),("return_39569",25),("walk_46133",20)):
        r = tracks[name]
        require(r["after"]["max_step"] < limit and r["after"]["max_substep"] < .4,
                "Excessive support step on "+name)
    require(tracks["host_39643"]["before"]["max_step"]>46 and
            tracks["guest_40769"]["before"]["max_step"]>51 and
            abs(tracks["guest_47442"]["after"]["recorded_y_below_floor"][0])<3.,
            "Unexpected combat support profile")
    for x,z in ((10798.30,3112.18),(10796.46,3111.88)):
        require(c.heights(before,x,z)==c.heights(now,x,z), "Changed launch boundary")
    return dict(grades=grades,controls=checks,lime=chase,iris=tracks,
                scope="Floor heights at recorded XZ only. The new native attack trajectory is unmeasured.")


def verify(source, output):
    import arcpack, sbc
    raw, rows, g = _read(source)
    t = tc._surface(g)
    shape = _geometry(g,t)
    packed = Path(output).read_bytes()
    version, after = arcpack.read(packed)
    require(tc._compare_streams(raw, packed) == 526 and version == 17 and
            len(after) == len(rows) and [i for i,(a,b) in enumerate(zip(rows,after)) if a!=b] == [1,25],
            "Unexpected archive changes")
    blob = after[1][2]
    require(blob == after[25][2] == _replace(g,shape), "Collision and shell disagreement")
    new = sbc.parse(blob)
    require(sbc.write_gu(new) == blob and sbc.grid_mem(new) == new["gridmem"] and
            new["aabb"] == sbc.build_aabbs(new) and
            new["grids"] == [sbc.build_grid(new,0,131,78)], "Index or AABB round trip")
    require(all(g[k] == new[k] for k in ("bbox","groups","bvh","nG","ver")) and
            new["verts"].startswith(g["verts"]) and new["polys"].startswith(g["polys"]),
            "Unexpected original vertex, polygon, bounds or mask change")
    for key, size in (("tris",32),("aabb",28)):
        lo,hi = SLOTS[0]*size, (SLOTS[1]+1)*size
        require(new[key][:lo] == g[key][:lo] and new[key][hi:len(g[key])] == g[key][hi:],
                "Unrelated triangle or bound changed")
    updated = tc._surface(new)
    require(updated[:22774] == t[:22774] and updated[22774:] == shape["shoulder"],
            "Packed shape mismatch")
    bounds = np.frombuffer(g["bbox"],"<f4").reshape(2,4)
    vertices = np.frombuffer(new["verts"],"<f4").reshape(-1,4)
    require(np.all(vertices >= bounds[0]) and np.all(vertices <= bounds[1]),
            "New vertex outside original part bounds")
    triangles = tc._triangles(new)
    for slot in SLOTS:
        i = slot*32
        a,b,d = triangles[slot]
        n = np.cross(b-a,d-a)
        require(n[1] > 1 and np.max(abs(n/np.linalg.norm(n)-struct.unpack_from("<3f",new["tris"],i)))<1e-6
                and new["tris"][i+18:i+32] == g["tris"][32*SLOTS[0]+18:32*SLOTS[0]+32]
                and struct.unpack_from("<5H",new["polys"],slot*10)==(slot,65535,65535,65535,18),
                "Invalid normal or material")
    return dict(source=SOURCE, archive=digest(packed), ground=digest(blob), geometry=SHAPE,
                unchanged_compressed=526, replaced=SLOTS[:2], added=SLOTS[2:],
                vertices=new["nC"], faces=new["nA"], refs=new["grids"][0]["n"],
                proof=_proof(t,updated,shape))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collision", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--tools", type=Path)
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()
    if args.tools:
        sys.path.insert(0, str(args.tools.resolve()))
    report = (verify if args.verify_only else build)(args.collision, args.output)
    print(json.dumps(report, indent=2, allow_nan=False))
