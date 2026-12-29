"""Compare an observed paired hunt with the exact triangular patch that was packed.

This is a position check, not a claim that a particular action was grounded.
Use native actor coordinates separately from corrected map markers.
Count distinct positions and adjacent moving pairs separately from raw samples.
"""
import argparse
import csv
import json
import math
from pathlib import Path
import sys

from chase_floor import heights


def monster(path, index=10):
    with path.open(encoding="utf-8", errors="replace") as data:
        for line in data:
            if "[glide]" not in line:
                continue
            fields = line.split()
            if len(fields) == 19 and fields[1] == "[glide]":
                yield int(fields[2]), *map(float, fields[index:index+3])


def hunter(path, offset):
    with path.open(encoding="utf-8-sig", newline="") as data:
        reader = csv.reader(data)
        header = next(reader)
        labels = "time interval frame x y z room hp mx my mz monsterRoom monsterHP runs".split()
        if header != [side+"_"+k for side in ("host", "guest") for k in labels]:
            raise ValueError("Expected two 14-column hunter observations")
        for row in reader:
            if len(row) != 28:
                raise ValueError("Incomplete paired observation")
            if row[offset+6] != "1" or int(row[offset+7]) <= 0:
                continue
            yield int(row[offset+2]), *map(float, row[offset+3:offset+6])


def survey(rows, faces, reference=(10882., 2926.)):
    vertices = [point for triangle in faces for point in triangle]
    xs, _, zs = zip(*vertices)
    left, right, low, high = min(xs), max(xs), min(zs), max(zs)
    records = []
    for frame, x, y, z in rows:
        if not all(map(math.isfinite, (x, y, z))):
            raise ValueError("Invalid coordinates")
        if not (left <= x <= right and low <= z <= high):
            continue
        support = heights(faces, x, z)
        if not support:
            continue
        if support[-1]-support[0] > .01:
            raise ValueError("Ambiguous floor inside patch")
        records.append([frame, x, y, z, support[0], round(y-support[0], 4)])
    if not records:
        return {"samples": 0}, []
    def distance(row):
        return math.hypot(row[1]-reference[0], row[3]-reference[1])
    nearby = [row for row in records if abs(row[5]) <= 1]
    nearest = min(records, key=distance)
    moving = [(a, b) for a, b in zip(records, records[1:])
              if b[0] == a[0]+1 and a[1:4] != b[1:4]]
    def change(pair):
        return abs(pair[0][2]-pair[1][2])
    worst = max(moving, key=change, default=None)
    return dict(samples=len(records), distinct_xyz=len({tuple(row[1:4]) for row in records}),
                within_one=len(nearby), unique_within_one=len({tuple(r[1:4]) for r in nearby}),
                closest=nearest, closest_xz=round(distance(nearest), 3),
                adjacent_moving_pairs=len(moving), largest_pair=worst,
                largest_adjacent_rise_or_drop=round(change(worst), 3) if worst else None,
                max_abs_gap=max(abs(r[5]) for r in records)), records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("host", "guest", "observations", "collision", "tools", "output"):
        parser.add_argument("--"+name, required=True, type=Path)
    layers = parser.add_mutually_exclusive_group()
    layers.add_argument("--bank", action="store_true", help="Check Trek 17 against the Trek 16 input.")
    layers.add_argument("--rim", action="store_true",
                        help="Check Trek 15 against its Trek 13 input. Default checks Trek 13 against Cedar.")
    args = parser.parse_args()
    sys.path.insert(0, str(args.tools.resolve()))
    if args.bank:
        from bank_collision import geometry
    elif args.rim:
        from rim_collision import geometry
    else:
        from trek_collision import geometry
    faces = geometry(args.collision)["shoulder"]
    tracks = {"Gunnar": hunter(args.observations, 0), "Lyra": hunter(args.observations, 14),
              "hostMonster": monster(args.host), "guestMonster": monster(args.guest),
              "hostMarker": monster(args.host, 16), "guestMarker": monster(args.guest, 16)}
    checked = {k: survey(rows, faces) for k, rows in tracks.items()}
    args.output.mkdir(parents=True, exist_ok=False)
    with (args.output/"Footprint.csv").open("x", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow("source frame x y z shoulderY gap".split())
        for key, (_, rows) in checked.items():
            writer.writerows([key, *row] for row in rows)
    summary = {key: value for key, (value, _) in checked.items()}
    (args.output/"Footprint.json").write_text(json.dumps(summary, indent=2, allow_nan=False)+"\n",
                                               encoding="utf-8")


if __name__ == "__main__":
    main()
