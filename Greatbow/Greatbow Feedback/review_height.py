"""Measure the vertical separation of actual game traces at shared ranges."""
from collections import defaultdict
import json
import math
from pathlib import Path
import re
import statistics
import sys

from review_flight import audit, BIND, FLIGHT, PEERS, SENT, vector

STEP = re.compile(r'\[gb-height\] slot=(\d+) native=(\d+) xyz=(\S+) dy=(\S+)')


def interpolate(samples, distance):
    """Return linear and local quadratic heights, without extrapolating."""
    for k in range(1, len(samples)):
        x, y = samples[k-1]
        u, v = samples[k]
        if not x <= distance <= u or u <= x:
            continue
        line = y + (v-y)*(distance-x)/(u-x)
        neighbors = [samples[j] for j in (k-2, k+1) if 0 <= j < len(samples)]
        if not neighbors:
            return line, None
        z, w = min(neighbors, key=lambda p: abs(p[0]-distance))
        if z in (x, u):
            return line, None
        curvature = ((w-y)/(z-x) - (v-y)/(u-x))/(z-u)
        return line, line + (distance-x)*(distance-u)*curvature
    return None, None


def reference_errors(start, velocity, samples):
    """Independently advance one reference tick at a time from the shooter.

    A query between adjacent ticks uses a quadratic through three reference
    points from the same gravity phase. This never bridges a dropped frame.
    """
    vx, vy, vz = velocity
    speed = math.hypot(vx, vz)
    lift = .0017367 * math.hypot(speed, vy)
    rows = [(0., start[1])]
    forward = speed
    errors = []
    for xyz in samples:
        distance = ((xyz[0]-start[0])*vx + (xyz[2]-start[2])*vz)/speed
        if not 0 <= distance < 50000:
            raise ValueError("Sample outside forward flight")
        while rows[-1][0] < distance or len(rows) < 7:
            tick = len(rows)
            forward *= 1.-.0001523
            vy += lift
            lift *= 1.-.0001523
            x, y = rows[-1]
            if tick > 4:
                y -= .24
            rows.append((x+forward, y+vy))
            if tick > 4:
                vy -= .48
        _, expected = interpolate(rows[:5] if distance <= rows[4][0] else rows[4:], distance)
        if expected is None:
            raise ValueError('Reference does not bracket observed position')
        errors.append(abs(expected-xyz[1]))
    return errors


def summary(values):
    if not values:
        return dict(n=0)
    return dict(n=len(values), median=statistics.median(values), maximum=max(values))


def measure(root):
    bindings, starts = {}, {}
    shots, paths, rates = [], defaultdict(list), []
    # Use a single combat interval with stable targets after entering the map.
    for peer in PEERS:
        text = (root/f'p{peer+1}/log.txt').read_text(errors='replace')
        rates.append([int(n) for n in re.findall(r'\[control\] frame rate target (\d+)', text)])
        for owner, n in SENT.findall(text):
            shots.append((int(owner), int(n)))
        for owner, n, native in BIND.findall(text):
            bindings[peer, int(owner), int(n)] = int(native)
        for slot, native, pos, vel in FLIGHT.findall(text):
            starts.setdefault((peer, int(slot), int(native)), (vector(pos), vector(vel)))
        for slot, native, pos, dy in STEP.findall(text):
            paths[peer, int(slot), int(native)].append(vector(pos))
    errors, linear, missing = defaultdict(list), defaultdict(list), []
    sampled = set()
    reference = []
    step_counts = [0]*4
    remote_comparisons = 0
    for owner, shot in shots:
        keys = [(p, owner, shot if p == owner else bindings.get((p, owner, shot))) for p in PEERS]
        if not all(key in starts and paths[key] for key in keys):
            missing.append([owner, shot])
            continue
        start, vel = starts[keys[owner]]
        for i, key in enumerate(keys):
            step_counts[i] += len(paths[key])
            reference.extend(reference_errors(start, vel, paths[key]))
            if i != owner and rates[i] and rates[owner] and rates[i][-1] != rates[owner][-1]:
                remote_comparisons += 1
        length = math.hypot(vel[0], vel[2])
        def project(xyz):
            return (sum((xyz[j]-start[j])*vel[j] for j in (0, 2))/length, xyz[1])
        traces = [[project(starts[k][0]), *map(project, paths[k])] for k in keys]
        for distance in (250, 500, 1000, 1500, 2000):
            ref_line, ref = interpolate(traces[owner], distance)
            for p in PEERS:
                if p == owner:
                    continue
                line, y = interpolate(traces[p], distance)
                if line is not None and ref_line is not None:
                    linear[distance].append(abs(line-ref_line))
                if y is not None and ref is not None:
                    errors[distance].append(abs(y-ref))
                    sampled.add(p)
                    sampled.add(owner)
    return dict(against_reference=summary(reference), frame_targets=rates, positions=sum(map(len, paths.values())),
                steps_per_client=step_counts, different_fps_pairs=remote_comparisons,
                missing_height_traces=missing, sampled_clients=sorted(sampled),
                quadratic={d: summary(v) for d, v in errors.items()},
                linear={d: summary(v) for d, v in linear.items()})


if __name__ == '__main__':
    root = Path(sys.argv[1])
    result = audit(root)
    heights = result['height'] = measure(root)
    result['passed'] &= (not heights['missing_height_traces'] and all(heights['frame_targets'])
                         and heights['different_fps_pairs'] > 0
                         and heights['against_reference'].get('n') == heights['positions']
                         and heights['against_reference']['maximum'] < .01
                         and len(heights['sampled_clients']) == 4
                         and len({fps[-1] for fps in heights['frame_targets'] if fps}) >= 2
                         and heights['quadratic'].get(1000, {}).get('n', 0) >= 3
                         and heights['quadratic'][1000]['maximum'] < .1)
    print(json.dumps(result, indent=2))
    sys.exit(0 if result['passed'] else 1)
