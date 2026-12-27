"""Audit native landing observations and optional provisional contact writes."""
from bisect import bisect_left
from pathlib import Path
import math

from drift_metrics import _delta, _ms
from glide_draws import read_draws
from glide_flight import HIGH


def _ms_between(a, b):
    return round(1000*(a-b), 3)


def _draw(row):
    if row is None:
        return None
    return dict(frame=row.frame, time=row.stamp, qpc=row.now, hp=row.hp, pos=list(row.actor),
                epoch=row.epoch, serial=row.serial, published=row.published,
                age_ms=_ms_between(row.now, row.published) if row.serial else None)


def _events(path):
    checks, writes, calls = [], [], []
    with path.open(encoding='utf-8-sig', errors='replace') as stream:
        for line in stream:
            if '[touch-check]' in line:
                w = line.split()
                assert w[3:13:2] == ['age','owner','path','high','previous']
                assert w[13::4] == ['native','target','contact']
                checks.append(dict(at=_ms(line), time=w[0], serial=int(w[2]),
                    age_ms=round(1000*float(w[4]), 3), owner=bool(int(w[6])), path=bool(int(w[8])),
                    high=int(w[10]), previous=int(w[12]), native=list(map(float, w[14:17])),
                    target=list(map(float, w[18:21])), contact=bool(int(w[22]))))
            elif '[touch-ground]' in line:
                w = line.split()
                assert w[3:8:2] == ['hp','elapsed','at'] and len(w) == 11
                writes.append(dict(at=_ms(line), time=w[0], serial=int(w[2]), hp=int(w[4]),
                    elapsed_ms=round(1000*float(w[6]), 3), pos=list(map(float, w[8:11]))))
            elif '[glide-flight]' in line:
                w = line.split()
                calls.append(dict(at=_ms(line), serial=int(w[2]), age=float(w[4]), move=int(w[12])))
    return checks, writes, calls


def _frame(frames, evidence):
    if not evidence:
        return None
    row = frames[evidence['frame']]
    assert row.stamp == evidence['time'] and list(row.actor) == evidence['pos'] and row.hp == evidence['hp']
    return row


def _ground(window, host_frames, guest_frames, guest, by_serial):
    actors = window['actors']
    host = _frame(host_frames, actors['owner_arrival'])
    follower = _frame(guest_frames, actors['native_arrival'])
    status = 'after_window' if actors['native_arrival_after_window'] else 'in_window'
    if not follower and actors.get('late_native_arrival'):
        follower = _frame(guest_frames, actors['late_native_arrival']['first'])
        status = 'after_search'
    if not host or not follower:
        status = 'missing_host' if not host else 'missing_guest'
    drop = window['landing']['drop']
    pub = by_serial.get(drop['serial']) if drop else None
    result = dict(host_ground=_draw(host), guest_ground=_draw(follower), arrival_status=status,
        host_window_draws=actors['host_draws'], guest_window_draws=actors['guest_draws'],
        missing_guest_window=not actors['guest_draws'],
        drop_serial=drop['serial'] if drop else None, drop_publication=_draw(pub),
        drop_to_owner_ms=_ms_between(host.now, pub.published) if host and pub else None,
        drop_to_guest_ms=_ms_between(follower.now, pub.published) if follower and pub else None,
        drop_pose_error=round(math.dist(pub.actor, drop['pos']), 4) if pub else None,
        arrival_delay_ms=None, extra_airborne_draws=None, worst_extra_y=None,
        worst_extra_gap_y=None, extra_draws=[], intervening_guest_draws=None)
    if host and follower:
        between = [g for g in guest if host.now <= g.now < follower.now]
        air = [g for g in between if g.actor[1] > HIGH]
        result.update(arrival_delay_ms=_ms_between(follower.now, host.now),
            intervening_guest_draws=len(between),
            extra_airborne_draws=len(air) if actors['guest_draws'] else None,
            worst_extra_y=max((g.actor[1] for g in air), default=None),
            worst_extra_gap_y=max((round(abs(g.actor[1]-host.actor[1]), 3) for g in air), default=None),
            extra_draws=[_draw(g) for g in air])
    return result


def _confirmation(window, checks, calls, by_serial):
    """Distinguish the first accepted pose from the later landing authorization."""
    ordinary = window['migration']
    landings = [m for m in ordinary['events'] if m['kind'] == 'landing']
    assert len(landings) == ordinary['landings'] <= 1
    reported = [c for c in calls if c['move'] == 2]
    if calls:
        assert [c['serial'] for c in reported] == [m['serial'] for m in landings]
    result = dict(landing_count=len(landings), landing=landings[0] if landings else None,
                  landing_confirmation_ms=None, distinct_ground_updates=None,
                  confirmation_status='no_landing' if not landings else 'missing_callbacks')
    if not reported:
        return result
    end = reported[0]
    drop = window['landing']['drop']
    origin = checks[0]['serial'] if checks else drop['serial'] if drop else None
    if origin is None:
        return result
    events = [r for r in calls if origin <= r['serial'] <= end['serial']]
    if not events or events[0]['serial'] != origin:
        return result
    first = events[0]
    distinct = list(dict.fromkeys(r['serial'] for r in events))
    assert first['move'] == 0 and all(c['move'] == 0 for c in events[:-1])
    if checks:
        assert abs(first['age']*1000-checks[0]['age_ms']) <= .056
    result.update(distinct_ground_updates=len(distinct), ground_serials=distinct,
                  confirmation_status='missing_publication')
    if origin in by_serial and end['serial'] in by_serial:
        begin_time = by_serial[origin].published + (checks[0]['age_ms']/1000 if checks else first['age'])
        end_time = by_serial[end['serial']].published + end['age']
        elapsed = _ms_between(end_time, begin_time)
        # Logged callback ages are rounded to 0.1 ms. Two logged ages can
        # put the reconstructed interval up to 0.1 ms below the C threshold.
        assert len(distinct) >= 3 and elapsed >= 64.899, (distinct, elapsed)
        result.update(landing_confirmation_ms=elapsed, confirmation_status='verified',
                      landing_qpc=round(end_time, 6))
    return result


def _contact(checks, writes, by_serial, guest, guest_times, traced):
    assert len({r['serial'] for r in checks}) == len(checks)
    assert len(writes) <= 1
    for check in checks:
        h = by_serial.get(check['serial'])
        error = math.dist(h.actor, check['target']) if h else None
        check.update(owner_pose_error=round(error, 4) if h else None,
                     owner_pose_verified=error <= .03 if h else None)
        if check['contact']:
            assert check['owner'] and check['path'] and check['high'] >= 3
            assert 0 <= check['age_ms'] <= 50.005 and 1 <= check['serial']-check['previous'] <= 3
    status = 'trace_absent' if not traced else 'no_check'
    if checks:
        status = 'decision_without_write' if any(c['contact'] for c in checks) else 'declined'
    result = dict(touch_checks=checks, touch_ground=writes[0] if writes else None,
                  first_draw_after_contact=None, contact_status=status)
    if not writes:
        return result
    write = writes[0]
    check, = [c for c in checks if c['serial'] == write['serial'] and c['contact']]
    assert math.dist(write['pos'], check['target']) < .01
    assert write['elapsed_ms'] >= check['age_ms'] and write['hp'] > 0
    h = by_serial.get(write['serial'])
    if not h:
        result['contact_status'] = 'missing_publication'
        return result
    error = math.dist(write['pos'], h.actor)
    assert h.hp == write['hp'] and error <= .03 and check['owner_pose_verified'], (h, write)
    applied = h.published + write['elapsed_ms']/1000
    write.update(qpc=round(applied, 6), owner_pose_error=round(error, 4), owner_pose_verified=True,
                 owner_draw=_draw(h), relative_to_owner_draw_ms=_ms_between(applied, h.now))
    index = bisect_left(guest_times, applied)
    if index == len(guest):
        result['contact_status'] = 'missing_next_draw'
        return result
    g = guest[index]
    result.update(contact_status='verified', first_draw_after_contact=dict(**_draw(g),
        after_write_ms=_ms_between(g.now, applied), same_epoch=g.epoch == h.epoch,
        same_publication=g.epoch == h.epoch and g.serial == h.serial and g.published == h.published,
        error_to_write=round(math.dist(g.actor, write['pos']), 4),
        vertical_to_write=round(abs(g.actor[1]-write['pos'][1]), 3), airborne=g.actor[1] > HIGH))
    return result


def analyze(folder, windows):
    """Use the unchanged windows from glide_flight.analyze(folder)['windows']."""
    folder = Path(folder)
    host, guest = [read_draws(folder/(seat+'.txt')) for seat in ('HunterA','HunterB')]
    host_frames, guest_frames = [{r.frame:r for r in rows} for rows in (host, guest)]
    guest_times = [g.now for g in guest]
    checks, writes, calls = _events(folder/'HunterB.txt')
    flights = []
    for w in windows:
        left, right = (_ms('['+w[key]+']') for key in ('start','end'))
        def inside(t):
            return _delta(t, left) >= 0 and _delta(right, t) >= 0
        observed, applied, callbacks = [[r for r in records if inside(r['at'])]
                                        for records in (checks, writes, calls)]
        by_serial = {}
        for h in host:
            if h.serial and inside(_ms(h.stamp)):
                previous = by_serial.setdefault(h.serial, h)
                assert previous.published == h.published and previous.epoch == h.epoch
        row = dict(route=w['route']['name'], variant=w['route']['variant'],
                   start=w['start'], end=w['end'])
        row.update(_ground(w, host_frames, guest_frames, guest, by_serial))
        row.update(_confirmation(w, observed, callbacks, by_serial))
        row.update(_contact(observed, applied, by_serial, guest, guest_times, bool(checks or writes)))
        row['confirmation_preserved'] = None
        if applied:
            row['confirmation_preserved'] = (row['confirmation_status'] == 'verified' and
                row['landing_count'] == 1 and row['landing']['serial'] > applied[0]['serial'])
        flights.append(row)
    return dict(scope='Ground frames use native actor XYZ before chart substitution. Delay is signed '
        'guest minus host using the recorded performance-counter clocks. Additional airborne draws '
        'have Y above 1800 between those two readings. Peak gap uses the host landing height. '
        'After-window or after-search arrivals are separately corroborated follow-up observations. '
        'Missing draws do not establish when an actor actually landed. Touch and landing clocks are '
        'reconstructed from the owner publication clock plus the logged callback ages. No matching '
        'frame or conclusion about the rendered model is inferred from a missing trace.',
        checks=len(checks), contacts=len(writes), flights=flights,
        unassigned_checks=len(checks)-sum(len(r['touch_checks']) for r in flights),
        unassigned_contacts=len(writes)-sum(r['touch_ground'] is not None for r in flights))
