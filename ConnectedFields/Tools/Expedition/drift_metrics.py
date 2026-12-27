"""Measure same-PC monster separation from a single recorded two-client hunt.

The marker metric compares the owner's transmitted position with the guest's
native actor at display time. The paired metric instead uses two actor reads
and checks their in-game frame timestamps, not just the polling clock.
"""
import csv
import json
import math
from pathlib import Path
import re

MAX_SKEW_MS = 50
DAY_MS = 86_400_000
FRAME = re.compile(r'\[control\] frame (\d+)\s*$')


def _ms(line):
    # Both files use the same local clock with millisecond precision.
    return ((int(line[1:3])*60 + int(line[4:6]))*60 + int(line[7:9]))*1000 + int(line[10:13])


def _delta(a, b):
    # Signed elapsed time across midnight, for two reads within a single hunt.
    return (a-b+DAY_MS//2) % DAY_MS - DAY_MS//2


def _read(path, verb):
    frames, tracks = {}, {}
    with path.open(encoding='utf-8-sig', errors='replace') as stream:
        for line in stream:
            if '[control] frame ' in line:
                match = FRAME.search(line)
                if match:
                    frames[int(match[1])] = _ms(line)
            elif f'[field-track] {verb} ' in line:
                words = line.split()
                seq = int(words[3])
                if seq in tracks:
                    raise ValueError(f'{path.name} repeats marker {seq}. Supply one hunt per folder.')
                pos = tuple(map(float, words[7:10]))
                native = tuple(map(float, words[12:15])) if verb == 'used' else None
                tracks[seq] = (_ms(line), int(words[5]), pos, native)
    return frames, tracks


def _summary(gaps):
    ordered = sorted(gaps)
    n = len(ordered)
    above = sum(d > 1400 for d in ordered)
    def percentile(q):
        return round(ordered[math.ceil(n*q)-1], 4) if n else None
    return dict(samples=n, median=percentile(.5), p95=percentile(.95),
                p99=percentile(.99), max=percentile(1), over_1400=above,
                over_1400_pct=round(100*above/n, 3) if n else None)


def _markers(sent, used, start):
    gaps, ages = [], []
    expired = missing = 0
    # Never join separate bursts across unobserved frames. A run is sustained
    # if the direct observations span at least half a second and each pair
    # is consecutive in the outgoing stream and at most 250 ms apart.
    spans = []
    previous_seq = previous_time = None
    for seq, (at, hp, pos, native) in used.items():
        if not 0 < hp < start:
            continue
        if seq not in sent:
            missing += 1
            continue
        timestamp, owner_hp, owner_pos, _ = sent[seq]
        if hp != owner_hp or pos != owner_pos:
            raise ValueError(f'Marker {seq} differs between host and guest')
        age = _delta(at, timestamp)
        if not 0 <= age <= MAX_SKEW_MS:
            expired += 1
            continue
        d = math.dist(owner_pos, native)
        if not math.isfinite(d):
            raise ValueError(f'Invalid position at marker {seq}')
        gaps.append(d)
        ages.append(age)
        if d > 1400:
            if previous_seq == seq-1 and 0 <= _delta(at, previous_time) <= 250:
                spans[-1] += _delta(at, previous_time)
            else:
                spans.append(0)
            previous_seq, previous_time = seq, at
    return dict(**_summary(gaps), outside_age_window=expired, missing_owner_marker=missing,
                oldest_ms=max(ages, default=None), sustained_over_1400=sum(t >= 500 for t in spans),
                longest_over_1400_ms=max(spans, default=0))


def _paired(path, host, guest, start):
    if not path.is_file():
        return None
    gaps, skews = [], []
    missing = delayed = eligible = 0
    with path.open(newline='', encoding='utf-8-sig') as fp:
        for row in csv.DictReader(fp):
            if not 0 < int(row['host_monsterHP']) < start:
                continue
            if row['host_runs'] != '1' or row['guest_runs'] != '0':
                raise ValueError('Actor ownership changed. Split the trial at the handoff.')
            if not row['host_room'] == row['guest_room'] == row['host_monsterRoom'] == row['guest_monsterRoom']:
                continue
            if max(float(row[s+'_interval']) for s in ('host', 'guest')) > .1:
                continue
            if abs(float(row['host_time'])-float(row['guest_time'])) > .05:
                continue
            eligible += 1
            a = host.get(int(row['host_frame']))
            b = guest.get(int(row['guest_frame']))
            if a is None or b is None:
                missing += 1
                continue
            skew = abs(_delta(a, b))
            if skew > MAX_SKEW_MS:
                delayed += 1
                continue
            positions = [tuple(float(row[s+'_m'+axis]) for axis in 'xyz') for s in ('host', 'guest')]
            d = math.dist(*positions)
            if not math.isfinite(d):
                raise ValueError('Non-finite actor position')
            gaps.append(d)
            skews.append(skew)
    return dict(**_summary(gaps), polling_eligible=eligible, missing_frame=missing,
                outside_frame_window=delayed, max_frame_skew_ms=max(skews, default=None))


def assess(folder):
    """Return JSON-compatible in-game distances. Absent actor CSV gives paired=None."""
    folder = Path(folder)
    host, sent = _read(folder/'HunterA.txt', 'sent')
    guest, used = _read(folder/'HunterB.txt', 'used')
    if not sent:
        raise ValueError('No owner markers in HunterA.txt')
    start = next(iter(sent.values()))[1]
    return dict(starting_hp=start, max_skew_ms=MAX_SKEW_MS,
                marker=_markers(sent, used, start),
                paired=_paired(folder/'observations.csv', host, guest, start))


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path, help='Folder containing HunterA.txt and HunterB.txt')
    print(json.dumps(assess(parser.parse_args().folder), indent=2, allow_nan=False))
