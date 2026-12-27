"""Audit one four-Greatbow, combat interval in a traced LAN quest.

Use the owner's release number, never the observer's independent native counter.
Every native owner spark is in the denominator, even if its coordinate was lost.
"""
from collections import Counter, defaultdict
from pathlib import Path
import json
import math
import re
import sys
import statistics

PEERS = range(4)
XYZ = re.compile(r'\[gb-coordinate\] (local|remote) slot=(\d+) shot=(\d+) target=(\d+) area=(\d+) xyz=(\S+)')
HIT = re.compile(r'\[gb-link\] local impact slot=(\d+) shot=(\d+) target=(\d+)')
FLIGHT = re.compile(r'\[gb-flight\] slot=(\d+) native=(\d+) step=\d+ xyz=(\S+) v=(\S+)')
BIND = re.compile(r'\[gb-link\] bound slot=(\d+) shot=(\d+) native=(\d+)')
SENT = re.compile(r'\[gb-link\] sent slot=(\d+) shot=(\d+)')


def vector(text):
    xyz = tuple(map(float, text.split(',')))
    if len(xyz) != 3 or not all(map(math.isfinite, xyz)):
        raise ValueError('Invalid coordinate')
    return xyz


def spread(paths):
    angles, distances = [], []
    for owner, copies in paths:
        start, v = owner[0]
        length = math.hypot(v[0], v[2])
        if length < 1:
            continue
        ux, uz = v[0]/length, v[2]/length

        def at_range(path):
            last, prev = start, 0.
            for xyz, _ in path:
                t = (xyz[0]-start[0])*ux + (xyz[2]-start[2])*uz
                if t >= 1000 and prev < 1000:
                    return tuple(a+(b-a)*(1000-prev)/(t-prev) for a, b in zip(last, xyz))
                last, prev = xyz, t

        def angle(path):
            end = path[-1][0]
            return math.atan2(end[0]-path[0][0][0], end[2]-path[0][0][2])

        ref = at_range(owner)
        for other in copies:
            if len(other) > 1 and len(owner) > 1:
                angles.append(abs(math.degrees(math.remainder(angle(owner)-angle(other), math.tau))))
            obs = at_range(other)
            if ref and obs:
                distances.append(math.dist(ref, obs))
    return dict(headings=len(angles), max_degrees=max(angles, default=None),
                samples_at_1000=len(distances), median_at_1000=statistics.median(distances) if distances else None,
                max_at_1000=max(distances, default=None))


def audit(root):
    contacts, launches = Counter(), Counter()
    areas, unexpected = {}, []
    points = defaultdict(lambda: defaultdict(list))
    bindings, paths = {}, defaultdict(list)
    quest = None
    for i in PEERS:
        text = (root / f'p{i+1}/log.txt').read_text(errors='replace')
        sessions = re.findall(fr'\[gb-link\] quest=(\d+) slot={i}\b', text)
        if len(sessions) != 1 or quest not in (None, sessions[0]):
            raise ValueError(f'Missing quest or unexpected slot for client {i+1}')
        quest = sessions[0]
        for slot, shot, obs, src in re.findall(
                r'\[gb-fx\] contact slot=(\d+) shot=(\d+) observer=(\d+) shooter=(\d+)', text):
            areas[i, int(slot), int(shot)] = int(obs), int(src)
        unexpected.extend(re.findall(r'\[gb-link\] (?:matched|late) impact .*', text))
        for m in HIT.findall(text):
            key = tuple(map(int, m))
            if key[0] != i:
                raise ValueError('Unexpected contact owner')
            contacts[key] += 1
        for kind, slot, shot, target, area, pos in XYZ.findall(text):
            key = int(slot), int(shot), int(target)
            if (key[0] == i) != (kind == 'local'):
                raise ValueError('Inconsistent impact origin')
            points[key][i].append((int(area), vector(pos)))
        for slot, shot in SENT.findall(text):
            launches[int(slot), int(shot)] += 1
        for slot, shot, native in BIND.findall(text):
            bindings[i, int(slot), int(shot)] = int(native)
        for slot, native, pos, v in FLIGHT.findall(text):
            paths[i, int(slot), int(native)].append((vector(pos), vector(v)))
    impacts, incomplete, starts, matched_paths = [], [], [], []
    for key in sorted(set(contacts) | set(points)):
        group = points[key]
        owner, shot, target = key
        ref = group[owner]
        # An observer in another map must not see an impact. Only allow
        # this exception when the contact trace independently proves it.
        away = []
        for i in PEERS:
            observed, shooter = areas.get((i, owner, shot), (None, None))
            if i != owner and ref and shooter == ref[0][0] and observed != shooter:
                away.append(i)
        ok = (contacts[key] == 1 and len(ref) == 1 and (owner, shot) in launches
              and all(group[i] == ([] if i in away else ref) for i in PEERS))
        impacts.append(dict(slot=owner, shot=shot, target=target, match=ok, outside_slots=away,
                            owner_sparks=contacts[key], area_xyz=[group[i] for i in PEERS]))
    for (owner, shot), count in sorted(launches.items()):
        rows = [paths.get((i, owner, shot if i == owner else bindings.get((i, owner, shot))))
                for i in PEERS]
        if count != 1 or not all(rows):
            incomplete.append([owner, shot])
            continue
        matched_paths.append((rows[owner], [rows[i] for i in PEERS if i != owner]))
        rows = [r[0] for r in rows]
        starts.append([max(math.dist(r[j], rows[owner][j]) for r in rows) for j in (0, 1)])
    relay = (root/'relay.log').read_text()
    bursts = [len(re.findall(fr' {i} burst_drop udp ', relay)) for i in (2, 3, 4)]
    stress = all(f' {i} delay 950 65 0' in relay and f' {i} burst_ms 950 3100' in relay
                 for i in (2, 3, 4)) and all(bursts)
    matched = sum(row['match'] and not row['outside_slots'] for row in impacts)
    eligible = sum(not row['outside_slots'] for row in impacts)
    flight = spread(matched_paths)
    launch_ok = bool(starts and all(pos <= .001 and vel <= .0001 for pos, vel in starts)
                     and flight['headings'] and flight['max_degrees'] < .01)
    return dict(flight=flight, launches=sum(launches.values()), complete_flights=len(starts),
                missing_flights=incomplete, max_start_position_error=max((r[0] for r in starts), default=None),
                max_start_velocity_error=max((r[1] for r in starts), default=None),
                burst_drop_log_entries=bursts, severe=bool(stress),
                native_contacts=sum(contacts.values()), all_present=eligible, exact_four_way=matched,
                unexpected_effects=unexpected,
                passed=bool(stress and launch_ok and eligible and all(row['match'] for row in impacts)
                            and not incomplete and not unexpected),
                impacts=impacts)


if __name__ == '__main__':
    result = audit(Path(sys.argv[1]))
    print(json.dumps(result, indent=2))
    sys.exit(0 if result['passed'] else 1)
