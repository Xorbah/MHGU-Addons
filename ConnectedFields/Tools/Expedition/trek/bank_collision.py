"""Rebuild the interior Area 2 bank on the original Trek 16 sync ground."""
import argparse
import copy
import json
import math
from pathlib import Path
import struct
import sys

import numpy as np

import chase_floor as c
from chase_scene import overlap
import rim_collision as rc
import trek_collision as tc
from trek_collision import digest, require

SOURCE = "34e0a20a4fa773f6b0e646baede11f8effe660d72fd855f0294b89ef36010a24"
GROUND = "73a045509bdb8adf9455a844577cbe8ce4ea03ffb2df81bf2197aa16e6032079"
SHAPE = "8420b386510260303350709ced90586a42b7552e8a84e50e0e5e7a2c8b79a71d"
SLOTS = (22804,22805,22814,22815,22816,22817)
REPLACEMENTS = (0,1,10,11,12,13)
ACTIVE = 22774


def _read(source):
    import arcpack, sbc
    require(__debug__, "Run without -O")
    raw = Path(source).read_bytes()
    require(digest(raw)==SOURCE, "Expected original Trek 16 m01.arc")
    version, records = arcpack.read(raw)
    require(version==17 and len(records)==528 and
            records[1][:2]==(tc.GROUND,sbc.T_SBC) and
            records[25][:2]==(tc.GROUND+"-shell",sbc.T_SBC) and
            records[1][2]==records[25][2] and digest(records[1][2])==GROUND,
            "Incorrect original ground or shell")
    g = sbc.parse(records[1][2])
    require(g["nA"]==g["nB"]==22814 and g["nC"]==15452 and
            len(g["parts"])==len(g["grids"])==g["bvh"]["nodes"]==1 and
            g["parts"][0]["pairs"]==(0,22814,0,22814,0,15452), "Unexpected ground layout")
    return raw, records, g


def _shape(g, t):
    xyz = np.frombuffer(g["verts"],"<f4").reshape(-1,4)[:,:3].astype(float)
    ground = {str(i):t[i] for i in (2610,2612,2984,2989,3016,3404,3418,3493)}
    for i, indices in zip(c.DECK,rc.DECK):
        ground[str(i)] = xyz[list(indices)].tolist()
    retained = [t[i] for i in c.DECK]+t[22755:ACTIVE]
    shoulder = t[ACTIVE:]
    require(len(shoulder)==10, "Unexpected shoulder size")
    a, corner, b = shoulder[0]
    _, v, _ = shoulder[1]
    # The quarter split preserves the old lower bank at the chase and
    # traverse, while the second point evens out the cross-bank run-up.
    j, h = c.blend(a,corner,.25), (10712.,81.,3102.)
    shoulder[:2] = [c.f32((a,j,b)),c.f32((a,v,j))]
    shoulder.extend(c.f32(f) for f in ((j,v,h),(h,v,corner),(h,corner,b),(h,b,j)))
    result = dict(shoulder=shoulder, retained=retained, ground=ground)
    require(digest(json.dumps(result,sort_keys=True,separators=(",",":"),
                              allow_nan=False).encode("ascii"))==SHAPE, "Unexpected bank geometry")
    return result


def geometry(source):
    """Return the exact triangle positions shared with visible cover."""
    g = _read(source)[2]
    return _shape(g,tc._surface(g))


def _replace(g, shape):
    import sbc
    vv,tt,pp = map(bytearray,(g["verts"],g["tris"],g["polys"]))
    vertices = {bytes(vv[i:i+12]):i//16 for i in range(0,len(vv),16)}
    def index(p):
        key = struct.pack("<3f",*p)
        if key not in vertices:
            vertices[key] = len(vv)//16
            vv.extend(key+bytes(4))
        return vertices[key]
    attrs = {g["tris"][i*32+18:i*32+32] for i in SLOTS[:2]}
    require(len(attrs)==1, "Distinct source masks")
    tail = attrs.pop()
    require(struct.unpack_from("<H",tail)[0]==18, "Unexpected collision material")
    for i, j in zip(SLOTS,REPLACEMENTS):
        face = shape["shoulder"][j]
        a,b,d = np.asarray(face,float)
        n = np.cross(b-a,d-a)
        require(n[1]>1 and math.hypot(n[0],n[2])<.44*n[1], "Unsafe bank face")
        n /= np.linalg.norm(n)
        record = struct.pack("<3f3H",*n,*map(index,face))+tail
        if i==len(tt)//32:
            pp.extend(struct.pack("<5H",i,65535,65535,65535,18))
        tt[32*i:32*i+32] = record
    new = copy.deepcopy(g)
    require((len(tt)//32,len(pp)//10,len(vv)//16)==(22818,22818,15454), "Unexpected new buffers")
    new.update(tris=bytes(tt),polys=bytes(pp),verts=bytes(vv),nA=22818,nB=22818,nC=15454)
    new["parts"][0]["pairs"] = (0,22818,0,22818,0,15454)
    new["aabb"] = sbc.build_aabbs(new)
    new["grids"] = [sbc.build_grid(new,0,131,78)]
    return sbc.write_gu(new)


def _unique(t):
    """Analytic XZ overlap against every upward triangle in the run-up."""
    def box(f):
        for side in (lambda p:p[0]-10450.,lambda p:10712.-p[0],
                     lambda p:p[2]-3040.,lambda p:3102.-p[2]):
            f = c.clip(f,side)
        return f
    def measure(f):
        return abs(sum(c.area(f[0],f[i-1],f[i]) for i in range(2,len(f))))/2
    local = [(i,f) for i,f in enumerate(t) if max(v[0] for v in f)>=10450 and
             min(v[0] for v in f)<=10712 and max(v[2] for v in f)>=3040 and min(v[2] for v in f)<=3102]
    checks = {}
    for j in (6,7,10):
        tri = t[ACTIVE+j]
        area = measure(box(tri))
        other = sum(measure(box(overlap(f,tri))) for i,f in local if i!=ACTIVE+j)
        require(area>2000 and other<1e-6, "Missing or competing pre-launch support")
        checks[str(j)] = dict(area=area,other=other)
    return checks


# Two independent ten-frame traversals from Lilac. The old Iris attack
# samples and the converse crossing are already recorded in rim_collision.
LILAC = (
    (10499.20,42.06,2885.10),(10538.45,45.97,2887.45),(10577.71,45.70,2889.80),
    (10616.98,45.44,2892.15),(10656.25,45.17,2894.50),(10695.53,44.90,2896.85),
    (10734.81,44.63,2899.20),(10774.09,44.37,2901.55),(10813.37,51.26,2903.90),
    (10852.65,57.12,2906.25),(10505.28,43.75,2885.46),(10544.55,45.93,2887.81),
    (10583.83,45.66,2890.16),(10623.11,45.39,2892.51),(10662.39,45.13,2894.86),
    (10701.67,44.86,2897.22),(10740.95,44.59,2899.57),(10780.23,44.33,2901.92),
    (10819.51,52.18,2904.27),(10858.79,58.04,2906.62),
)


def _proof(t,after,shape):
    old, new = t[ACTIVE:],after[ACTIVE:]
    moved = [new[j] for j in REPLACEMENTS]
    require(rc._outline(old[:2])==rc._outline(moved) and
            abs(sum(c.area(*f) for f in old[:2])-sum(c.area(*f) for f in moved))<.001 and
            all(c.area(*f)>1 for f in moved), "Changed bank footprint or boundary")
    peak = lambda faces:max(math.hypot(*c.plane(f)[:2]) for f in faces)
    require(peak(new)<=peak(old)<.45, "Peak grade increased")
    room = [q for i,q in enumerate(t[:22755]) if i not in c.DECK and
            max(p[0] for p in q)>=10250 and min(p[0] for p in q)<=11200 and
            max(p[2] for p in q)>=2260 and min(p[2] for p in q)<=3350]
    deck = {int(k):face for k,face in shape["ground"].items()}
    checks = c.controls(deck,room+[deck[i] for i in c.DECK],shape["retained"],new,room)
    before = room+shape["retained"]+old
    now = room+shape["retained"]+new
    chase = rc._track(now,c.OBSERVED)
    reference = rc._track(before,c.OBSERVED)
    require(abs(chase["max_step"]-4.29389)<.0001 and
            abs(chase["max_step"]-reference["max_step"])<.0001 and
            chase["max_substep"]<.04, "Lost the historical chase controls")
    error = 0.
    for x,y,z in LILAC:
        heights = c.heights(now,x,z)
        require(len(heights)==1 and abs(heights[0]-max(c.heights(before,x,z)))<.0001,
                "Changed a measured Lilac traversal")
        error = max(error,abs(heights[0]-y))
    require(error<.0051, "Lost measured traversal support")
    tracks = {name:dict(before=rc._track(before,pts),after=rc._track(now,pts))
              for name,pts in rc.IRIS.items()}
    for name,r in tracks.items():
        require(r["after"]["max_step"]<=r["before"]["max_step"]+.0001 and
                r["after"]["max_substep"]<.4, "Worse recorded support step on "+name)
    for name,limit in (("host_39643",22.2),("guest_40769",26.6)):
        r = tracks[name]
        prior = max(r["before"]["recorded_y_below_floor"])
        current = max(r["after"]["recorded_y_below_floor"])
        require(current<limit and prior-current>7.5, "Unimproved bank support on "+name)
    return dict(grades=[math.hypot(*c.plane(f)[:2]) for f in moved],peak_grade=peak(new),
                controls=checks,lime=chase,lilac=dict(samples=len(LILAC),peak_error=error),
                iris=tracks,scope="Packed support at recorded XZ. No prediction of the next attack pose.")


def verify(source, output):
    import arcpack, sbc
    raw, records, g = _read(source)
    t = tc._surface(g)
    shape = _shape(g,t)
    packed = Path(output).read_bytes()
    version, updated = arcpack.read(packed)
    require(tc._compare_streams(raw,packed)==526 and version==17 and len(updated)==len(records)
            and [i for i,(a,b) in enumerate(zip(records,updated)) if a!=b]==[1,25],
            "Unexpected changes outside the ground and shell")
    blob = updated[1][2]
    require(blob==updated[25][2]==_replace(g,shape), "Unexpected packed ground or shell")
    new = sbc.parse(blob)
    require(sbc.write_gu(new)==blob and sbc.grid_mem(new)==new["gridmem"] and
            new["aabb"]==sbc.build_aabbs(new) and new["grids"]==[sbc.build_grid(new,0,131,78)],
            "Bad acceleration tables")
    require(all(g[k]==new[k] for k in ("bbox","groups","bvh","nG","ver")) and
            new["verts"].startswith(g["verts"]) and new["polys"].startswith(g["polys"]),
            "Unexpected bounds, mask, vertex or polygon change")
    for key,size in (("tris",32),("aabb",28)):
        lo, hi = SLOTS[0]*size, (SLOTS[1]+1)*size
        require(new[key][:lo]==g[key][:lo] and new[key][hi:len(g[key])]==g[key][hi:],
                "Unexpected triangle or box change")
    after = tc._surface(new)
    require(after[:ACTIVE]==t[:ACTIVE] and after[ACTIVE:]==shape["shoulder"], "Packed geometry mismatch")
    bounds = np.frombuffer(g["bbox"],"<f4").reshape(2,4)
    verts = np.frombuffer(new["verts"],"<f4").reshape(-1,4)
    require(np.all(verts>=bounds[0]) and np.all(verts<=bounds[1]), "Vertex outside original bounds")
    tri = tc._triangles(new)
    for slot in SLOTS:
        i = 32*slot
        a,b,d = tri[slot]
        n = np.cross(b-a,d-a)
        require(n[1]>1 and np.max(abs(n/np.linalg.norm(n)-struct.unpack_from("<3f",new["tris"],i)))<1e-6
                and new["tris"][i+18:i+32]==g["tris"][32*SLOTS[0]+18:32*SLOTS[0]+32]
                and struct.unpack_from("<5H",new["polys"],slot*10)==(slot,65535,65535,65535,18),
                "Bad face normal or material")
    return dict(source=SOURCE,archive=digest(packed),ground=digest(blob),geometry=SHAPE,
                unchanged_compressed=526,replaced=SLOTS[:2],added=SLOTS[2:],
                vertices=new["nC"],faces=new["nA"],refs=new["grids"][0]["n"],unique=_unique(after),
                proof=_proof(t,after,shape))


def build(source, output):
    output = Path(output)
    require(Path(source).resolve()!=output.resolve(), "Use a separate output")
    raw, _, g = _read(source)
    data = tc._container(raw,_replace(g,_shape(g,tc._surface(g))))
    output.parent.mkdir(parents=True,exist_ok=True)
    if not output.exists():
        with output.open("xb") as f:
            f.write(data)
    require(output.read_bytes()==data, "Refusing to overwrite a different archive")
    return verify(source,output)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collision",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--tools",type=Path)
    parser.add_argument("--verify-only",action="store_true")
    args = parser.parse_args()
    if args.tools:
        sys.path.insert(0,str(args.tools.resolve()))
    print(json.dumps((verify if args.verify_only else build)(args.collision,args.output),
                     indent=2,allow_nan=False))
