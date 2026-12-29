"""Offline 303 control. No gameplay hooks or position writes.

Use with trek/travel_floor.py, numpy and the same DE arcpack/sbc modules.
Inputs are local files. The optional C output is a design reference only.
"""
import argparse
import csv
from hashlib import sha256
import io
import json
import math
import os
from pathlib import Path
import struct
import sys
import zlib

HERE = Path(__file__).resolve().parent
RUN, TURN = 0x5902, 0x1d02
SPAWN = (30852., -474., 19985.)
TURN_POINT = (16706., 50., 5682.)
RADIUS, LEAD = 400., 190.
FIELDS = ("frame", "monsterRoom", "monsterHP", "act", "monsterX", "monsterY", "monsterZ", "qy", "qw")
TELEMETRY_SHA256 = "b51729c4c6d35d5746a3d15cb6c331fe4938b7f6eafa46756c97f246e7978cda"
CONTROLS = {
    "Midnight": (2230, 3456, 3460, 283, 1840, "0cbe183fa91b1d298014e38d64b6494ea9fb48d600898897d0ef166eb4d37f2d"),
    "Repeat": (2188, 6027, 6038, 298, 1720, "016a4d4283bcc29eb9300f9047bff0ea1eb72856b04343d7dd1b04919b34bc6e"),
}
# XZ design stations from the registered 3->2 deck. The public V4 path
# inventory includes only its Maccao routes. No packed vertices required.
DECK = ((26555.,18870.), (25304.363,17720.761), (23711.389,16104.125),
        (22790.350,15072.372), (21242.180,13156.114), (20652.381,12347.331),
        (19755.194,10916.704), (19459.784,10363.567), (18934.56,9190.4))
EXIT = ((18620,8210), (18350,8000), (18040,7630), (17750,7410), (17200,7020),
        (16900,6810), (16750,6610), (16680,6480), (16648,6350), (16643,6170),
        (TURN_POINT[0],TURN_POINT[2]))


def require(ok, explanation):
    if not ok:
        raise ValueError(explanation)


def compact(midnight, repeat):
    """Retain only two native run records through the first observed turn."""
    text = io.StringIO(newline="")
    out = csv.writer(text, lineterminator="\n")
    out.writerow(("trial", *FIELDS))
    for name, path in zip(CONTROLS, (midnight, repeat)):
        raw = Path(path).read_bytes()
        require(sha256(raw).hexdigest() == CONTROLS[name][-1], "Unrecognized "+name+" control")
        rows = csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
        for row in rows:
            out.writerow([name] + [row[k] for k in FIELDS])
            if int(row["act"]) != RUN:
                break
    controls(text.getvalue())
    return text.getvalue()


def controls(text):
    grouped = {key: [] for key in CONTROLS}
    for row in csv.DictReader(io.StringIO(text)):
        require(row["trial"] in grouped, "Unrecognized trial")
        pos = tuple(float(row["monster"+a]) for a in "XYZ")
        q = (float(row["qy"]), float(row["qw"]))
        require(int(row["monsterRoom"]) == 1 and all(map(math.isfinite, pos)) and
                .98 <= math.hypot(*q) <= 1.01, "Missing merged-room position or yaw")
        grouped[row["trial"]].append((int(row["frame"]), int(row["act"]), int(row["monsterHP"]), pos, q))
    for key, records in grouped.items():
        first, final, turn, n, health, _ = CONTROLS[key]
        require(len(records) == n+1 and (records[0][0], records[-2][0], records[-1][0]) ==
                (first, final, turn), "Incomplete "+key+" control")
        require(all(r[1] == RUN for r in records[:-1]) and records[-1][1] == TURN and
                all(r[2] == health for r in records), "Wrong control HP or action")
        require(all(0 < b[0]-a[0] <= 26 and 0 < math.dist(a[3],b[3]) <= 159
                    for a,b in zip(records,records[1:])), "Discontinuous control")
        require(math.dist(records[-2][3],TURN_POINT) <= 30 and
                math.dist(records[-1][3],TURN_POINT) <= 45, "No observed Area 2 turn")
    return grouped


def entry(path, name, kind, size):
    """Read just the small record, retaining no game assets."""
    with Path(path).open("rb") as f:
        magic, version, count = struct.unpack("<4sHH", f.read(8))
        require(magic == b"ARC\0" and 0 < count <= 8192, "Invalid ARC table")
        f.seek(12)
        rows = struct.iter_unpack("<64s4I", f.read(80*count))
        match = [(length, offset) for n,t,length,_,offset in rows
                 if n.rstrip(b"\0") == name and t == kind]
        require(len(match) == 1, "Missing or ambiguous record")
        length, offset = match[0]
        require(0 < length <= 4096, "Unexpected record size")
        f.seek(offset)
        stream = zlib.decompressobj()
        record = stream.decompress(f.read(length), size+1)
        require(stream.eof and len(record) == size, "Invalid compressed record")
        return record


def inspect_assets(quest, enemy):
    info = {"spawn_record_checked": False, "body_template_checked": False}
    if quest:
        q = entry(quest, rb"quest\boss\setEmMain\b_m01em066_00", 0x2553701d, 32)
        require(struct.unpack_from("<I4f", q, 12) == (1,-98.,*SPAWN), "Wrong 303 spawn")
        info.update(spawn_record_checked=True, quest_sha256=sha256(Path(quest).read_bytes()).hexdigest())
    if enemy:
        d = entry(enemy, rb"enemy\dt_base\em066_00_dtbase", 0x59d9c3da, 652)
        require(d[:4] == b"DTB\0" and d[54] == 2, "Unexpected em066 map-hit records")
        body = [struct.unpack_from("<13f",d,55+52*i) for i in range(2)]
        params = [(r[0],r[1],r[2],r[-1]) for r in body]
        require(params == [(0.,150.,LEAD,RADIUS),(0.,190.,LEAD,300.)], "Changed map-hit records")
        info.update(body_template_checked=True, nominal_local_xyz_radius=params)
    return info


def design(g, np):
    # Route around the wall north of the stock straight join. Place the
    # tie-in between both floor layers only where each lies within 10 units.
    def ground(x,z,lower=False):
        h = g.heights(x,z)
        require(bool(h), "Missing center support")
        return np.array((x,h[0 if lower else -1],z),float)
    spawn = ground(SPAWN[0], SPAWN[2])
    require(abs(spawn[1]-SPAWN[1]) < 1., "Wrong spawn surface")
    before = [spawn, ground(29200,19280), ground(27800,19220), ground(27000,19065)]
    before += [ground(x,z) for x,z in DECK] + [ground(18680,8330,True)]
    heights = g.heights(18650,8270)
    require(len(heights) == 2 and 0 < heights[1]-heights[0] < 20, "Unsupported rim")
    knots = before+[np.array((18650.,sum(heights)/2,8270.))]+[ground(x,z) for x,z in EXIT]
    xyz = []
    for a,b in zip(knots,knots[1:]):
        steps = math.ceil(math.dist(a[::2],b[::2])/85.)
        for i in range(steps):
            p = a+(b-a)*(i/steps)
            if i:
                h = g.heights(p[0],p[2])
                require(bool(h), "Missing interpolated floor")
                p[1] = min(h,key=lambda y:abs(y-p[1]))
            xyz.append(p)
    # Check the coordinates actually represented in the exported C array.
    return np.asarray(xyz+[knots[-1]],np.float32).astype(float)


def sweep(g, xyz, headings, np):
    """Vertical prisms along measured chords. No assertion of live hit size."""
    front = xyz.copy()
    front[:,::2] += LEAD*headings
    counts = dict(root_400=0, projected_300=0, projected_400=0)
    for i,(a,b) in enumerate(zip(xyz,xyz[1:])):
        counts["root_400"] += int(g.blocked(a,b,RADIUS,550.))
        for radius in (300,400):
            counts["projected_"+str(radius)] += int(g.blocked(front[i],front[i+1],radius,550.))
    return counts


def generate(g, tf, np):
    xyz = design(g,np)
    report = g.audit(xyz)
    require(report["ok"], "Ground validation failed "+str(report["issues"][:2]))
    delta = np.diff(xyz[:,::2],axis=0)
    heading = delta/np.linalg.norm(delta,axis=1)[:,None]
    tangent = np.vstack([heading[0],heading[:-1]+heading[1:],heading[-1]])
    tangent /= np.linalg.norm(tangent,axis=1)[:,None]
    contacts = sweep(g,xyz,tangent,np)
    require(not contacts["root_400"] and not contacts["projected_300"], "Blocked reference")
    for a,b in zip(xyz,xyz[1:]):
        _,_,side = tf._segment(a,b)
        require(not g.gaps(a,b,None) and all(not g.gaps(a+side*d,b+side*d,170.)
                for d in (-RADIUS,RADIUS)), "Unsupported center or shoulder")
    # Keep the library's conservative binned width even when 400 passes.
    summary = {k:report[k] for k in ("length","min_half_width","max_grade","unsupported")}
    summary.update(points=len(xyz),root_400_side_rails_pass=True,wall_prism_contacts=contacts,
                   max_height_step=float(np.max(np.abs(np.diff(xyz[:,1])))),
                   use="offline reference only")
    header = ("/* Offline 303 design only. Include after declaring TravelPoint. */\n"
              "#ifndef TETSU_REFERENCE_32_H\n#define TETSU_REFERENCE_32_H\n"+
              tf.c_array("travel_32",report)+"#endif\n")
    return summary, header


def recorded(g, rows, np):
    run = rows[:-1]
    xyz = np.array([r[3] for r in run])
    yaw = np.array([r[4] for r in run])
    yaw /= np.linalg.norm(yaw,axis=1)[:,None]
    y,w = yaw.T
    headings = np.column_stack((2*y*w,w*w-y*y))
    evidence = []
    errors = []
    for p in xyz:
        levels = g.heights(p[0],p[2])
        require(bool(levels), "Recorded position lacks a floor")
        errors.append(min(abs(p[1]-h) for h in levels))
    require(max(errors)<1, "Recorded sample off terrain")
    for i,(a,b) in enumerate(zip(xyz,xyz[1:])):
        require(not g.gaps(a,b,None), "Actual XZ support gap")
        require(not g.blocked(a,b,.01), "Wall intersects native root chord")
        spans = g.gaps(a,b)
        if spans:
            evidence.append(dict(frames=[run[i][0],run[i+1][0]],start=a.tolist(),end=b.tolist(),
                                 rise=float(b[1]-a[1]),chord_outside_10=sum(v-u for u,v in spans)))
    # Preserve seam exposure. Interpolating sparse records across two layers
    # outside tolerance is not a demonstrated airborne or teleporting frame.
    return dict(run_samples=len(run),action="2/89",first=run[0][0],last=run[-1][0],
                first_xyz=run[0][3],last_xyz=run[-1][3],turn_2_29_frame=rows[-1][0],
                turn_xyz=rows[-1][3],hp=run[0][2],max_frame_gap=max(b[0]-a[0] for a,b in zip(rows,rows[1:])),
                length=float(np.linalg.norm(np.diff(xyz,axis=0),axis=1).sum()),
                largest_sample_floor_error=max(errors),xz_holes=0,center_wall_hits=0,
                height_chord_exceptions=evidence,wall_prism_contacts=sweep(g,xyz,headings,np))


def analyze(g,tf,np,text):
    require(sha256(text.encode()).hexdigest() == TELEMETRY_SHA256, "Changed controls")
    samples = controls(text)
    tracks = {key:recorded(g,rows,np) for key,rows in samples.items()}
    summary, header = generate(g,tf,np)
    return dict(quest=303,species="em066",collision_sha256=g.sha,
                telemetry_sha256=sha256(text.encode()).hexdigest(),
                source_csv_sha256={k:v[-1] for k,v in CONTROLS.items()},controls=tracks,
                reference=summary,conclusion="Both historical runs enter the Area 2 turn unaided. No override.",
                limits=["Single-player controls in combined native room 1. Neither starts at spawn.",
                        "Chords connect sparse observations. They do not prove every frame or multiplayer.",
                        "Approximate wall prisms span feet +4 to +550, with yaw or reference tangent +190.",
                        "DTB dimensions do not prove selected row, scale or runtime collision."]), header


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collision",type=Path,required=True,help="Local merged m01.arc")
    parser.add_argument("--trek",type=Path,default=HERE,help="Folder containing travel_floor.py")
    parser.add_argument("--tools",type=Path,help="Folder containing arcpack.py and sbc.py")
    parser.add_argument("--quest",type=Path,help="Optional q0000303.arc")
    parser.add_argument("--enemy",type=Path,help="Optional em066_00.arc")
    parser.add_argument("--controls",type=Path,default=HERE/"tetsu_32.csv")
    parser.add_argument("--originals",nargs=2,type=Path,metavar=("MIDNIGHT","OUTBOUND"),
                        help="Verify both original external logs against the reduced controls")
    parser.add_argument("--header",type=Path,help="Write a new optional reference-only C header")
    args = parser.parse_args()
    text = args.controls.read_text(encoding="ascii")
    if args.originals:
        require(compact(*args.originals)==text,"Control/recording mismatch")
    assets = inspect_assets(args.quest,args.enemy)
    for name in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS"):
        os.environ[name] = "1"
    sys.path.insert(0,str(args.trek.resolve()))
    if args.tools:
        sys.path.insert(0,str(args.tools.resolve()))
    import numpy as np
    import travel_floor as tf
    result, header = analyze(tf.FloorRoutes(args.collision),tf,np,text)
    result.update(assets=assets)
    if args.header:
        with args.header.open("x",encoding="ascii",newline="\n") as f:
            f.write(header)
    print(json.dumps(result,indent=2,allow_nan=False))


if __name__=="__main__":
    main()
