"""Replay the two Area 2 to 1 routes at their recorded publication cadence."""
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import tempfile

from field import ROOT
from glide_draws import nearest, read_draws

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[1]/'Review/Expedition/Glide'
NONE, AIR, LAND, REWIND = range(4)
NEGATIVE = ('no_contact', 'no_match', 'wrong_action', 'wrong_ground',
            'new_identity', 'stale_sample', 'no_landing_contact')


def _sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _sources(folder):
    events = {}
    with (folder/'HunterA.txt').open(encoding='utf-8-sig', errors='replace') as stream:
        for line in stream:
            if '[hop-source]' not in line:
                continue
            w = line.split()
            if int(w[4]) == 0x6402:
                serial = int(w[2])
                assert serial not in events
                events[serial] = dict(serial=serial, time=w[0], before=float(w[6]),
                    pos=[float(w[10]), float(w[8]), float(w[11])], hp=int(w[13]))
    return events


def _samples(host, guest, events, first, last):
    rise, drop = events[first], events[last]
    assert rise['pos'][1]-rise['before'] > 300 and drop['before']-drop['pos'][1] > 300
    # Six prior and eight following publications cover takeoff and settling.
    # Use the actor column, not the chart position. A draw's native position
    # can already be one frame ahead of the published serial shown beside it.
    rows = [h for h in host if first-6 <= h.serial <= last+8]
    assert [h.serial for h in rows] == list(range(first-6, last+9))
    assert len({h.epoch for h in rows}) == 1 and rows[0].epoch
    assert all(h.hp == rise['hp'] == drop['hp'] > 0 and 0 <= h.now-h.published <= .18 for h in rows)
    assert all(a.now < b.now and a.published < b.published for a,b in zip(rows, rows[1:]))
    start = next(i for i,h in enumerate(rows) if math.dist(h.actor, rise['pos']) < .05)
    stop = next(i for i,h in enumerate(rows) if math.dist(h.actor, drop['pos']) < .05)
    assert start >= 3 and start < stop and abs(rows[start-1].actor[1]-rise['before']) < .05
    assert abs(rows[stop-1].actor[1]-drop['before']) < .05
    assert max(h.actor[1] for h in rows[start:stop]) > 9000
    assert len(rows)-stop >= 3 and all(math.dist(h.actor, drop['pos']) < 350 for h in rows[stop:])
    times = [g.now for g in guest]
    samples = []
    for i,h in enumerate(rows):
        g = guest[nearest(times, h.now)]
        assert abs(g.now-h.now) <= .100 and g.hp == h.hp
        samples.append(dict(serial=h.serial, hp=h.hp, published=h.published, now=h.now,
            host=list(h.actor), guest=list(g.actor), guest_skew_ms=round((g.now-h.now)*1000, 3),
            host_frame=h.frame, guest_frame=g.frame, ground=i >= stop))
    return samples, start, stop


def _trial(exe, capture, variant, host, guest, events, first, last):
    samples, start, stop = _samples(host, guest, events, first, last)
    data = ''.join(' '.join(map(str, [s['serial'], s['hp'], s['published'], s['now'],
                   *s['host'], *s['guest'], int(s['ground'])]))+'\n' for s in samples)
    out = subprocess.run([str(exe)], input=data, text=True, check=True,
                         stdout=subprocess.PIPE).stdout.splitlines()
    result = [list(map(int, line.split())) for line in out]
    assert [r[0] for r in result] == [s['serial'] for s in samples]
    assert all(len(r) == 2+len(NEGATIVE) for r in result)
    moves = [r[1] for r in result]
    assert moves[:start] == [NONE]*start
    assert moves.count(AIR) >= 3 and moves.count(LAND) == 1, (capture, variant, moves)
    # Detour's 151.675 ms old publication must be ignored without losing
    # the known approach. The next fresh publication resumes the same trip.
    assert all(m == NONE for s, m in zip(samples, moves) if s['now']-s['published'] > .090)
    if variant == 'boundary':
        decisions = {s['serial']: m for s, m in zip(samples, moves)}
        assert [decisions[k] for k in (9410, 9411, 9412)] == [AIR, NONE, AIR]
    confirmed = moves.index(LAND)
    assert confirmed >= stop+2 and all(m == NONE for m in moves[stop:confirmed])
    assert all(m in (NONE, REWIND) for m in moves[confirmed+1:])
    elapsed = samples[confirmed]['now']-samples[stop]['now']
    assert elapsed >= .065, (capture, variant, elapsed)
    rejected = {}
    for j, name in enumerate(NEGATIVE, start=2):
        checks = [r[j] for r in result]
        if name in ('no_contact', 'no_match', 'wrong_action'):
            assert all(m == NONE for m in checks), (capture, name, checks)
        else:
            # Mutations begin at the recorded touchdown only. The same valid
            # approach must have reached the policy before testing rejection.
            assert checks[:stop] == moves[:stop]
            assert all(m == NONE for m in checks[stop:]), (capture, name, checks[stop:])
        rejected[name] = dict(air=checks.count(AIR), landings=checks.count(LAND),
                              rewinds=checks.count(REWIND))
    for row, move in zip(samples, moves):
        row['decision'] = move
    return dict(capture=capture, variant=variant, route='2->1', launch=events[first],
                touchdown=events[last], first_air=samples[moves.index(AIR)]['serial'],
                ground_serial=samples[stop]['serial'], confirmed_serial=samples[confirmed]['serial'],
                stable_updates=confirmed-stop+1, landing_confirmation_ms=round(elapsed*1000, 3),
                air=moves.count(AIR), landings=moves.count(LAND), rewinds=moves.count(REWIND),
                max_guest_skew_ms=max(abs(s['guest_skew_ms']) for s in samples),
                negative=rejected, samples=samples)


def replay():
    """Compile the policy and return all four observed approaches and controls."""
    if not __debug__:
        raise RuntimeError('Arrival replay requires Python assertions')
    detour = 'Detour' if (BASE/'Detour/HunterA.txt').is_file() else 'Live'
    trials = {'First': [('valley', 16804, 16902)], 'Interrupted': [('valley', 5969, 6054)],
              detour: [('boundary', 9390, 9431), ('valley', 9706, 9791)]}
    zig = ROOT.parent/'windows-tools/ziglang/zig.exe'
    env = os.environ.copy()
    env.setdefault('ZIG_GLOBAL_CACHE_DIR', str(ROOT.parent/'zig-global-cache'))
    env.setdefault('ZIG_LOCAL_CACHE_DIR', str(ROOT.parent/'zig-local-cache'))
    flights = []
    with tempfile.TemporaryDirectory(dir=ROOT) as temp:
        exe = Path(temp)/'arrivals.exe'
        subprocess.run([str(zig), 'cc', '-std=c11', '-O0', '-UNDEBUG', '-Wall', '-Wextra',
                        '-Werror', str(HERE/'test_arrivals.c'), '-o', str(exe)],
                       cwd=ROOT, env=env, check=True)
        for capture, cases in trials.items():
            folder = BASE/capture
            events = _sources(folder)
            host, guest = [read_draws(folder/(seat+'.txt')) for seat in ('HunterA', 'HunterB')]
            for variant, first, last in cases:
                flights.append(_trial(exe, capture, variant, host, guest, events, first, last))
    return dict(scope='Offline policy decisions only. Each host draw supplies its native XYZ, serial, '
        'published time and draw clock. Native coordinates can lead the serial by one frame. '
        'Travel action 0x6402 is observed at both edges and assumed throughout, including six '
        'prior and eight subsequent publications. A matching live identity and continuing independent '
        'corroboration are assumed for the positive trial. Guest XYZ is the nearest available native '
        'draw within 100 ms and may be reused. The original guest track is fed back after every '
        'decision, so repeated rewind decisions do not measure live corrections. Ground timing starts '
        'at the draw matching the recorded landing coordinates.',
        policy=_sha(HERE/'arrivals.h'), test=_sha(HERE/'test_arrivals.c'),
        migration=_sha(HERE/'migration.h'), replica=_sha(HERE/'replica.h'),
        decisions=dict(none=NONE, air=AIR, land=LAND, rewind=REWIND),
        negative_tests=list(NEGATIVE), flights=flights)


if __name__ == '__main__':
    print(json.dumps(replay(), indent=2, allow_nan=False))
