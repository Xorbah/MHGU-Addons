"""Audit recorded Jurassic Frontier flights without starting a game or replaying policy.

Usage: python -B glide_flight.py <folder containing HunterA.txt and HunterB.txt>
"""
from pathlib import Path
import csv
import json
import math

from drift_metrics import DAY_MS, MAX_SKEW_MS, _delta, _ms, _read
from hop_reads import _clock, _summary, analyze as direct_reads

TRAVEL = 0x6402
HIGH = 1800                  # Same observation threshold as verify_migration.
WATCH_MS = 105000           # Recovery period in migration.h.
ARRIVAL_SEARCH_MS = 2000    # Only extend the native landing search, never flight metrics.


def _launch(p):
    x, y, z = p
    return math.hypot(x-32100, z+13000) <= 4500 and abs(y-790) <= 600


def _arrival(p):
    x, y, z = p
    return math.hypot(x-12750, z+3350) <= 1000 and abs(y+45) <= 240


def _arrival_one(p):
    # Both observed approaches end on the same ground near Area 1.
    x, y, z = p
    return math.hypot(x, z-2358) <= 1000 and abs(y+318) <= 150


def _launch_two(p):
    # Two distinct upper launches on the longer route into Area 1.
    # Neither is a landing gate for the 5->2 route.
    x, y, z = p
    return (_arrival(p) or (math.hypot(x-13205, z+2492) <= 450 and abs(y-506) <= 150)
            or (math.hypot(x-12862, z+1431) <= 300 and abs(y-372) <= 110))


def _boundary_start(p):
    x, y, z = p
    return math.hypot(x-14980, z+3386) <= 300 and abs(y+71) <= 110


def _boundary_end(p):
    # Live 9390–9431. The drop ends just west of the 1/2 boundary, on
    # different ground from the 4->2 landing and the longer 2->1 arc.
    x, y, z = p
    return math.hypot(x-7476, z+531) <= 300 and abs(y+50) <= 110


def _parallel_start(p):
    # Late 11331–11376 flies south of the earlier boundary route.
    x, y, z = p
    return math.hypot(x-15131, z+2179) <= 250 and abs(y+113) <= 100


def _parallel_end(p):
    x, y, z = p
    return math.hypot(x-7558, z-61) <= 250 and abs(y+82) <= 90


def _parallel_native(p):
    # The guest touched down farther along the same flight line and then
    # moved back towards the host. Do not expand the host's landing gate.
    x, y, z = p
    return _parallel_end(p) or (math.hypot(x-6942, z-243) <= 160 and abs(y+80) <= 90)


def _north_start(p):
    x, y, z = p
    return math.hypot(x-16100, z+5000) <= 280 and abs(y+90) <= 110


def _north_end(p):
    x, y, z = p
    return math.hypot(x-8054, z+1335) <= 250 and abs(y+97) <= 95


def _north_native(p):
    # Sixth's guest landed farther along the flight line before walking
    # back. Only guest observations may use this second footprint.
    x, y, z = p
    return _north_end(p) or (math.hypot(x-7638, z+1146) <= 160 and abs(y+96) <= 95)


# Observed on the recovery hunt. These are audit boundaries only. They
# cannot enable a new long-distance correction in the game module.
def _launch_four(p):
    x, y, z = p
    return math.hypot(x-25000, z+6400) <= 1250 and abs(y-160) <= 300


def _west_two(p):
    x, y, z = p
    return math.hypot(x-8610, z+695) <= 750 and abs(y+65) <= 180


def _events(folder, frames):
    sources, moves, actions, guest_hp = [], [], [], {}
    areas = {'HunterA': [], 'HunterB': []}
    bridges, draws = [], set()
    for seat in ('HunterA', 'HunterB'):
        with (folder/(seat+'.txt')).open(encoding='utf-8-sig', errors='replace') as fp:
            for line in fp:
                if '[glide] ' in line:
                    draws.add(seat)
                elif seat == 'HunterA' and '[hop-source]' in line:
                    w = line.split()
                    if int(w[4]) == TRAVEL:
                        sources.append(dict(at=_ms(line), serial=int(w[2]), before=float(w[6]),
                            pos=[float(w[10]), float(w[8]), float(w[11])], hp=int(w[13])))
                elif '[field]' in line and ' hunter ' in line and ' monster ' in line:
                    w = line.split()
                    j = w.index('monster')+1
                    areas[seat].append(dict(at=_ms(line), area=int(w[j]), pos=list(map(float, w[j+1:j+4]))))
                elif seat == 'HunterB' and '[migration]' in line:
                    w = line.split()
                    moves.append(dict(at=_ms(line), kind=w[2], serial=int(w[3]), action=int(w[5]),
                        gap=float(w[7]), pos=list(map(float, w[9:12])),
                        guest_hp=int(w[13]), host_hp=int(w[15])))
                elif seat == 'HunterB' and '[field-track] used ' in line:
                    w = line.split()
                    guest_hp[int(w[3])] = int(w[11])  # w[5] is a copy of the host's HP.
                elif seat == 'HunterB' and ('[replica] bridge ' in line or '[rollback]' in line):
                    bridges.append((_ms(line), line.strip()))
    path = folder/'HunterA/hunt.csv'
    if path.is_file():
        with path.open(encoding='utf-8-sig', newline='') as fp:
            for r in csv.DictReader(fp):
                frame = int(r['frame'])
                if int(r['act']) == TRAVEL and frame in frames:
                    actions.append(dict(at=frames[frame], frame=frame, hp=int(r['monsterHP'])))
    return sources, moves, actions, guest_hp, areas, bridges, draws


def _spans(rows):
    """Find owner excursions only. Missing takeoff/landing evidence remains visible."""
    start = None
    for i, row in enumerate(rows):
        if row['pos'][1] > HIGH:
            if start is None:
                start = i
        elif start is not None:
            yield start, i
            start = None
    if start is not None:
        yield start, len(rows)


def _metrics(pairs):
    return dict(samples=len(pairs), hp_mismatches=sum(p['host_hp'] != p['guest_hp'] for p in pairs),
                vertical=_summary(pairs, 'vertical'), horizontal=_summary(pairs, 'horizontal'),
                distance=_summary(pairs, 'distance'), observations=pairs)


def _migration(events, sources):
    """Local publication serials are independent of the slower map-marker sequence."""
    by_serial = {s['serial']: s for s in sources}
    air = [m for m in events if m['kind'] == 'air']
    published = []
    for m in events:
        s = by_serial.get(m['serial'])
        if s is None:
            continue  # hop-source is only emitted for large changes in Y.
        published.append(dict(serial=m['serial'], elapsed_ms=_delta(m['at'], s['at']),
            hp_match=m['host_hp'] == s['hp'], action_match=m['action'] == TRAVEL,
            # The host prints two decimals and the follower prints one.
            position_match=all(abs(a-b) <= .056 for a, b in zip(m['pos'], s['pos']))))
    return dict(air=len(air), landings=sum(m['kind'] == 'landing' for m in events),
        ordered=all(b['serial'] > a['serial'] and _delta(b['at'], a['at']) >= 0
                    for a, b in zip(events, events[1:])),
        max_air_interval_ms=max((_delta(b['at'], a['at']) for a, b in zip(air, air[1:])), default=None),
        serials_between_air_writes=sum(max(0, b['serial']-a['serial']-1) for a, b in zip(air, air[1:])),
        sources=sources, publication_matches=published, events=events)


def _route(start, stop, arc, areas, touchdown):
    from_five = start is not None and _launch(start['pos'])
    boundary = start is not None and _boundary_start(start['pos'])
    parallel = start is not None and _parallel_start(start['pos'])
    north = start is not None and _north_start(start['pos'])
    from_two = boundary or parallel or north or (start is not None and _launch_two(start['pos']))
    to_two = stop is not None and _arrival(stop['pos'])
    destination = (_north_end if north else _parallel_end if parallel else
                   _boundary_end if boundary else _arrival_one)
    to_one = touchdown is not None and destination(touchdown['pos'])
    from_four = start is not None and _launch_four(start['pos'])
    west_two = touchdown is not None and _west_two(touchdown['pos'])
    name = ('5->2' if from_five and to_two else '2->1' if from_two and to_one
            else '4->2' if from_four and west_two else 'unknown')
    def labels(seat):
        changes = []
        for r in areas[seat]:
            if not changes or r['area'] != changes[-1]:
                changes.append(r['area'])
        return changes
    variant = ('north' if north else 'parallel' if parallel else
               'boundary' if boundary else 'valley') if name == '2->1' else None
    result = dict(name=name, variant=variant, departure_in_area5_gate=from_five, landing_in_area2_gate=to_two,
                  departure_in_area2_gate=from_two, landing_in_area1_gate=to_one,
                  departure_in_area4_gate=from_four, landing_in_west_area2_gate=west_two,
                  logged_host_areas=labels('HunterA'), logged_guest_areas=labels('HunterB'),
                  field_evidence=areas, ground_start=start, first_low_marker=stop)
    if start is not None:
        x, _, z = start['pos']
        vx, vz = ((8054-x, -1335-z) if north else (7558-x, 61-z) if parallel else
                  (7476-x, -531-z) if boundary else
                  (-x, 2358-z) if from_two else (8610-x, -695-z) if from_four
                      else (12750-x, -3350-z))
        length = math.hypot(vx, vz)
        if length:
            offsets = [(p['pos'][0]-x, p['pos'][2]-z) for p in arc]
            cross = max(abs(vx*dz-vz*dx)/length for dx, dz in offsets)
            along = [(vx*dx+vz*dz)/length for dx, dz in offsets]
            result.update(max_cross_track=round(cross, 2), forward_progress=all(
                b >= a-400 for a, b in zip(along, along[1:])),
                within_corridor=cross <= 1300 and min(along) >= -400 and max(along) <= length+1200)
    return result


def _late_arrival(guest, owner, arrival, right, cutoff):
    """Report an independent, delayed airborne-to-ground event outside the normal audit."""
    def observation(d):
        return dict(time=d.stamp, frame=d.frame, pos=list(d.actor), hp=d.hp)
    for airborne, first, second in zip(guest, guest[1:], guest[2:]):
        t = _ms(first.stamp)
        if _delta(t, right) <= ARRIVAL_SEARCH_MS:
            continue
        end = _ms(second.stamp)
        if _delta(end, right) > WATCH_MS or (cutoff is not None and _delta(end, cutoff) >= 0):
            break
        if (airborne.actor[1] > HIGH and arrival(first.actor) and arrival(second.actor)
                and 0 < _delta(t, _ms(airborne.stamp)) <= 250 and 0 < _delta(end, t) <= 250
                and math.dist(first.actor, second.actor) <= 350
                and airborne.hp == first.hp == second.hp == owner['hp'] > 0
                and airborne.epoch == first.epoch == second.epoch != 0):
            return dict(delay_ms=_delta(t, _ms(owner['time'])), airborne=observation(airborne),
                        first=observation(first), confirmation=observation(second))
    return None


def _actors(draws, inside, departure, arrival, guest_gate, high, rise, right, cutoff):
    """Use the native actor column on both HUD draws, never the packet or chart."""
    from glide_draws import pair_draws
    a, b = [[d for d in seat if inside(_ms(d.stamp))] for seat in draws]
    def edge(rows, predicate):
        for d in rows:
            if predicate(d):
                return dict(time=d.stamp, frame=d.frame, pos=list(d.actor), hp=d.hp)
    def arrived(d):
        return _delta(_ms(d.stamp), high) >= 0 and arrival(d.actor)
    def grounded(d):
        return (_delta(_ms(d.stamp), high) < 0 and departure(d.actor)
                and (rise is None or abs(d.actor[1]-rise['before']) < 50))
    pairs = []
    if all(draws):
        for h, g in pair_draws(*draws):
            if not inside(_ms(h.stamp)):
                continue
            p, q = h.actor, g.actor
            pairs.append(dict(host_timestamp=h.stamp, guest_timestamp=g.stamp,
                host=list(p), guest=list(q), host_hp=h.hp, guest_hp=g.hp,
                skew_ms=round(abs(g.now-h.now)*1000, 3), vertical=round(abs(p[1]-q[1]), 3),
                horizontal=round(math.hypot(p[0]-q[0], p[2]-q[2]), 3),
                distance=round(math.dist(p, q), 3)))
    host_end = edge(a, arrived)
    guest_end = edge(b, lambda d: _delta(_ms(d.stamp), high) >= 0 and guest_gate(d.actor))
    # In a native flight the guest can still be in the air at the end of
    # the owner window. Inspect the next draws only for ground contact.
    # Require a second nearby draw on the same ground to confirm a late
    # touchdown. Use the first timestamp and never pair these extra draws.
    if host_end and not guest_end:
        prior = None
        for d in draws[1]:
            t = _ms(d.stamp)
            if _delta(t, right) <= 0:
                continue
            if _delta(t, right) > ARRIVAL_SEARCH_MS or (cutoff is not None and _delta(t, cutoff) >= 0):
                break
            if not d.hp or not guest_gate(d.actor):
                prior = None
                continue
            if (prior and 0 <= _delta(t, _ms(prior.stamp)) <= 250
                    and math.dist(d.actor, prior.actor) <= 350 and prior.epoch == d.epoch):
                guest_end = edge([prior], lambda row: guest_gate(row.actor))
                break
            prior = d
    lag = _delta(_ms(guest_end['time']), _ms(host_end['time'])) if host_end and guest_end else None
    late = _late_arrival(draws[1], host_end, guest_gate, right, cutoff) if host_end and not guest_end else None
    return dict(**_metrics(pairs), host_draws=len(a), guest_draws=len(b),
                owner_last_ground=edge(reversed(a), grounded), native_last_ground=edge(reversed(b), grounded),
                owner_first_high=edge(a, lambda d: d.actor[1] > HIGH),
                native_first_high=edge(b, lambda d: d.actor[1] > HIGH),
                owner_arrival=host_end, native_arrival=guest_end, arrival_delay_ms=lag, late_native_arrival=late,
                native_arrival_after_window=bool(guest_end and not inside(_ms(guest_end['time']))))


def analyze(folder):
    """Return JSON-compatible per-flight evidence from one recorded two-client hunt."""
    folder = Path(folder)
    frames, sent = _read(folder/'HunterA.txt', 'sent')
    _, used = _read(folder/'HunterB.txt', 'used')
    if not sent:
        raise ValueError('No owner markers in HunterA.txt')
    sources, moves, actions, native_hp, areas, bridges, logged_draws = _events(folder, frames)
    rows = [dict(marker=i, at=t, hp=hp, pos=list(p)) for i, (t, hp, p, _) in sent.items()]
    for i, (at, hp, p, guest) in used.items():
        if i in sent and (hp, p) != sent[i][1:3]:
            raise ValueError(f'Marker {i} changed in transit')
    spans = list(_spans(rows))
    direct = []
    draws = [[], []]
    if spans and logged_draws:
        from glide_draws import read_draws
        draws = [read_draws(folder/(s+'.txt')) if s in logged_draws else [] for s in ('HunterA', 'HunterB')]
    if spans and any(0 < r['hp'] < rows[0]['hp'] for r in rows):
        direct = direct_reads(folder)['observations']
    windows = []
    matched = set()
    for index, (first, end) in enumerate(spans):
        arc = rows[first:end]
        high, last = arc[0]['at'], arc[-1]['at']
        low = rows[end] if end < len(rows) else None
        # Select each edge from the host only. Do not infer a guest landing
        # from an owner drop or a displayed map marker.
        nearby = [r for r in sources if -500 <= _delta(r['at'], high)
                  and _delta(r['at'], last) <= 500]
        rise = next((r for r in nearby if r['pos'][1]-r['before'] >= 90
                     and r['before'] <= HIGH), None)
        begin = rise['at'] if rise else high
        ground = next((r for r in reversed(rows[:first]) if 0 <= _delta(begin, r['at']) <= 500
                       and (rise is None or abs(r['pos'][1]-rise['before']) < 100)
                       and any(test(r['pos']) for test in (_launch, _launch_two, _boundary_start,
                                                           _parallel_start, _north_start, _launch_four))), None)
        north = ground is not None and _north_start(ground['pos'])
        parallel = ground is not None and _parallel_start(ground['pos'])
        boundary = ground is not None and _boundary_start(ground['pos'])
        from_two = ground is not None and _launch_two(ground['pos'])
        from_four = ground is not None and _launch_four(ground['pos'])
        departure_gate = (_north_start if north else _parallel_start if parallel else _boundary_start if boundary else
                          _launch_two if from_two else _launch_four if from_four else _launch)
        arrival_gate = (_north_end if north else _parallel_end if parallel else _boundary_end if boundary else
                        _arrival_one if from_two else _west_two if from_four else _arrival)
        guest_gate = _north_native if north else _parallel_native if parallel else arrival_gate
        # The 5->2 and boundary descents skip straight to ground. On the
        # longer 2->1 arc the first low marker may still be far above it.
        # Follow the recorded descending 0x6402 steps to the ground gate.
        drop = next((r for r in nearby if r['before'] > r['pos'][1] and
                     _delta(r['at'], high) >= 0 and arrival_gate(r['pos'])), None)
        ground_end = next((r for r in rows[end:] if 0 <= _delta(r['at'], last) <= 750
                           and arrival_gate(r['pos'])), None)
        endpoint = drop or ground_end
        touchdown = endpoint['at'] if endpoint else None
        # Older logs lack hop-source. Include the last ground marker and
        # any intermediate launch readings preceding the first high marker.
        left = begin-100 if rise else (ground['at'] if ground else high-250)
        confirm = next((m for m in moves if m['kind'] == 'landing' and
                        0 <= _delta(m['at'], last) <= 750), None)
        # Preserve the first-low-marker window used for the Late parallel
        # capture before its landing was classified. The separate drop
        # and actor arrival timestamps still use their own observations.
        right = (confirm['at'] if confirm else low['at'] if parallel and low else touchdown if touchdown is not None
                 else low['at'] if low else last)+100
        def inside(t):
            return _delta(t, left) >= 0 and _delta(right, t) >= 0
        flight = [r for r in rows if inside(r['at'])]
        events = [m for m in moves if inside(m['at'])]
        matched.update(m['serial'] for m in events)
        actions_here = [a for a in actions if -2000 <= _delta(a['at'], high)
                        and _delta(a['at'], right) <= 0]
        field = {seat: [r for r in records if -5000 <= _delta(r['at'], high)
                        and _delta(r['at'], right) <= 500] for seat, records in areas.items()}
        route = _route(ground, low, arc, field, endpoint)
        pairs, missing, late = [], [], []
        for row in flight:
            i, t, p = row['marker'], row['at'], row['pos']
            if i not in used:
                missing.append(i)
                continue
            at, hp, _, g = used[i]
            age = _delta(at, t)
            if not 0 <= age <= MAX_SKEW_MS:
                late.append(dict(marker=i, age_ms=age))
                continue
            pairs.append(dict(marker=i, host_timestamp=_clock(t), guest_timestamp=_clock(at),
                age_ms=age, host=p, guest=list(g), host_hp=hp, guest_hp=native_hp[i],
                vertical=abs(p[1]-g[1]), horizontal=round(math.hypot(p[0]-g[0], p[2]-g[2]), 4),
                distance=round(math.dist(p, g), 4)))
        reads = [r for r in direct if inside(_ms('['+r['host_timestamp']+']'))]
        # Search raw guest observations independently. A delayed native flight
        # can occur long after the owner marker has crossed the entire route.
        cutoff = rows[spans[index+1][0]]['at']-500 if index+1 < len(spans) else None
        watch = [(i, t, p) for i, (t, _, _, p) in used.items()
                 if _delta(t, left) >= 0 and _delta(t, right) <= WATCH_MS
                 and (cutoff is None or _delta(t, cutoff) < 0)]
        airborne = [(i, t, p) for i, t, p in watch if p[1] > HIGH]
        delayed = [i for i, t, p in airborne if _delta(t, right) > 0]
        arrival = next(((i, t) for i, t, p in watch if _delta(t, high) >= 0 and guest_gate(p)), None)
        hps = [r['hp'] for r in flight]
        windows.append(dict(start=_clock(left % DAY_MS), end=_clock(right % DAY_MS),
            takeoff=dict(first_high=arc[0], rise=rise, travel_actions=actions_here),
            landing=dict(last_high=arc[-1], drop=drop, first_ground_marker=ground_end, confirmation=confirm,
                confirmation_after_drop_ms=_delta(confirm['at'], drop['at']) if confirm and drop else None),
            duration_ms=_delta(touchdown, begin) if touchdown is not None else None,
            route=route, owner_peak=max(r['pos'][1] for r in arc), high_markers=len(arc),
            owner_markers=flight, max_marker_interval_ms=max((_delta(b['at'], a['at'])
                for a, b in zip(flight, flight[1:])), default=None),
            hp=dict(start=hps[0], end=hps[-1], constant=len(set(hps)) == 1, alive=min(hps) > 0,
                migration_mismatches=sum(m['guest_hp'] != m['host_hp'] for m in events)),
            migration=dict(**_migration(events, nearby), bridges=[s for t, s in bridges if inside(t)]),
            actors=_actors(draws, inside, departure_gate, arrival_gate, guest_gate, high, rise, right, cutoff),
            marker=dict(**_metrics(pairs), missing=missing, outside_age=late), direct=_metrics(reads),
            guest=dict(first_high_delay_ms=_delta(airborne[0][1], high) if airborne else None,
                high_readings=len(airborne), after_window_high_markers=delayed,
                first_arrival_marker=arrival[0] if arrival else None,
                first_arrival_after_owner_ms=_delta(arrival[1], touchdown) if arrival and touchdown is not None else None,
                observed_after_ms=max(0, _delta(watch[-1][1], right)) if watch else 0,
                rewinds=sum(m['kind'] == 'rewind' and 0 < _delta(m['at'], right) <= WATCH_MS
                    and (cutoff is None or _delta(m['at'], cutoff) < 0) for m in moves))))
    approaches = 'boundary, parallel and valley approaches. '
    if any(w['route']['variant']=='north' for w in windows):
        approaches = ('boundary, parallel, north and valley approaches. North uses the host touchdown '
                      'near (8054, -97, -1335) within 250 horizontally and 95 vertically. Guest-only '
                      'observations also accept (7638, -96, -1146) within 160 horizontally and 95 vertically. '
                      'That additional footprint cannot establish a host touchdown or authorize movement. ')
    return dict(scope='One window per run of owner marker Y > 1800. Times named at are local milliseconds '
        'since midnight. Edges use recorded 0x6402 rises and drops when present, otherwise high and low '
        f'ground marker times. Area 2 to 1 has {approaches}Field labels '
        'are map observations and can reflect the shared marker. Native actor reads establish arrival. '
        'Windows include 100 ms around the rise and landing where available. '
        'Marker compares rounded transmitted XYZ to the native guest before map substitution at age 0–50 ms. '
        'Direct uses mutually nearest independent control reads within 10 ms during live combat. Actors '
        'uses the native XYZ before chart substitution at paired HUD draws within 10 ms. If a guest '
        'is still airborne, two consecutive draws can confirm its arrival up to 2 seconds later, '
        'stopping before the next flight. A later native landing is reported separately only after a '
        'high reading and two nearby ground draws at unchanged HP and epoch. No follow-up draw enters '
        'the paired statistics. Migration gap '
        'is measured before correction. Only large owner height changes have publication logs. Serial '
        'gaps between observed writes need not indicate lost data. Guest delay uses first observed high '
        'readings, not exact takeoff. '
        'The 105 s follow-up ends early at the next flight or last available reading.',
        owner_markers=len(sent), guest_markers=len(used), windows=windows,
        unmatched_migrations=[m for m in moves if m['serial'] not in matched and m['kind'] != 'rewind'])


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    print(json.dumps(analyze(parser.parse_args().folder), indent=2, allow_nan=False))
