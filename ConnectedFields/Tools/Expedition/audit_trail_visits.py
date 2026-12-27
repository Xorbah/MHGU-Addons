"""Check two sampled walks against a connected stage's 3-D trail polylines.

Pass a Live folder containing observations.csv and paths.json. The sample
clock measures elapsed recorder time, not the game's quest clear time.
"""
import argparse
import csv
import json
import math
from pathlib import Path


def gates(points):
    """Endpoints and the three quarter marks by arc length, regardless of tessellation."""
    edges = [(a, b, math.dist(a, b)) for a, b in zip(points, points[1:]) if a != b]
    length = sum(d for a, b, d in edges)
    if not edges or not math.isfinite(length) or length <= 0 or any(len(p) != 3 for p in points):
        raise ValueError("Expected a finite, nonempty 3D trail")
    marks = [points[0]]
    for i in (1, 2, 3):
        remaining = length * i / 4
        for a, b, d in edges:
            if remaining <= d:
                marks.append([x + (y-x) * remaining/d for x, y in zip(a, b)])
                break
            remaining -= d
    return marks + [points[-1]]


def crossings(samples, trail, max_gap):
    width = float(trail['halfWidth'])
    if not 0 < width < math.inf:
        raise ValueError('Expected positive finite halfWidth')
    marks = gates(trail['points'])
    # A wide or folded trail can put neighbouring checkpoints inside each
    # other's radius. A stationary hunter must never satisfy two marks.
    spacing = min(math.dist(a, b) for i, a in enumerate(marks) for b in marks[:i])
    if spacing <= 0:
        raise ValueError('Overlapping trail markers need distinct waypoints')
    radius = min(width, spacing * .499)
    for order, labels in ((marks, trail['areas']), (marks[::-1], trail['areas'][::-1])):
        previous = None
        matched = []
        largest_gap = 0.
        for t, xyz, room, health in samples:
            if previous is None or previous[1] != room or t - previous[0] > max_gap or health <= 0:
                matched = []
            if matched:
                largest_gap = max(largest_gap, t - previous[0])
            previous = t, room
            if health <= 0:
                continue
            if matched and math.dist(xyz, order[0]) <= radius:
                matched = []
            if math.dist(xyz, order[len(matched)]) > radius:
                continue
            if not matched:
                largest_gap = 0.
            matched.append(t)
            if len(matched) == len(order):
                yield dict(areas=labels, room=room, radius=round(radius, 3),
                           times=matched, longest_sample_gap_s=round(largest_gap, 4))
                matched = []


def audit(path, max_gap=1.5):
    if not 0 < max_gap < math.inf:
        raise ValueError('Expected a positive finite maximum gap')
    trails = json.loads((path / 'paths.json').read_text(encoding='utf-8-sig'))['paths']
    with (path / 'observations.csv').open(newline='', encoding='utf-8-sig') as f:
        rows = list(csv.DictReader(f))
    if len(rows) < 2:
        raise ValueError('Need two or more paired observations')
    result = dict(rule='Five distinct samples in order at 0, 25, 50, 75 and 100 percent of 3D trail length, '
                       'Radii are limited to the half-width and 49.9% of the minimum mark spacing. '
                       'Positive HP and one room throughout. '
                       'This samples progress, not continuous surface contact, image quality or performance.',
                  max_gap_s=max_gap, paired_samples=len(rows), paths_in_stage=len(trails))
    for seat in ('host', 'guest'):
        samples = []
        faints = []
        for row in rows:
            t, x, y, z = (float(row[seat+'_'+k]) for k in ('time', 'x', 'y', 'z'))
            room, hp = (int(row[seat+'_'+k]) for k in ('room', 'hp'))
            if not all(map(math.isfinite, (t, x, y, z))) or (samples and t < samples[-1][0]):
                raise ValueError('Bad coordinate or clock')
            if samples and samples[-1][3] > 0 and hp == 0:
                faints.append(t)
            samples.append((t, (x, y, z), room, hp))
        walks = [w for trail in trails for w in crossings(samples, trail, max_gap)]
        result[seat] = dict(rooms=sorted({p[2] for p in samples}), zero_hp_at_s=faints,
                            walks=sorted(walks, key=lambda w: w['times'][0]))
    return result


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('live', type=Path)
    cli.add_argument('--max-gap', type=float, default=1.5)
    args = cli.parse_args()
    print(json.dumps(audit(args.live, args.max_gap), indent=2, allow_nan=False))
