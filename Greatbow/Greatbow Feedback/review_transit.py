"""Compare live paired Great Maccao telemetry without changing either game."""
import json
import math
import statistics
import sys
from pathlib import Path


def read_samples(root):
    with (root / 'pair.jsonl').open() as f:
        for line in f:
            t, host, guest = json.loads(line)
            yield t, [next((m for m in v['enemies'].values()
                            if m['id'] == 85 and m['hp'] < 100000), None)
                      for v in (host, guest)], [
                v['players'].get(str(v['slot']), {}).get('area') for v in (host, guest)]


def measure(root):
    # Timestamps describe the first recorded observation, not a render timestamp.
    moves = [[], []]
    zero = [None, None]
    previous = [None, None]
    distances = []
    split = []
    last = None
    worst_gap = 0
    for t, monsters, areas in read_samples(root):
        if last is not None:
            worst_gap = max(worst_gap, t - last)
        last = t
        for i, m in enumerate(monsters):
            if m is None:
                continue
            if previous[i] is not None and previous[i] != m['area']:
                moves[i].append([previous[i], m['area'], t, m['hp']])
            previous[i] = m['area']
            if not m['hp'] and zero[i] is None:
                zero[i] = [t, m['area'], m['act']]
        if not all(monsters):
            continue
        a, b = monsters
        if a['area'] != b['area']:
            split.append(t)
        elif a['hp'] and b['hp'] and areas == [a['area'], a['area']]:
            distances.append(math.dist(a['pos'], b['pos']))
    distances.sort()
    crossings = []
    if [x[:2] for x in moves[0]] == [x[:2] for x in moves[1]]:
        crossings = [dict(origin=a[0], destination=a[1], guest_minus_host_s=round(b[2]-a[2], 4))
                     for a, b in zip(*moves)]
    return dict(transitions=moves, matched_transitions=crossings, differing_area_samples=len(split),
                zero=zero, zero_guest_minus_host_s=round(zero[1][0]-zero[0][0], 4) if all(zero) else None,
                max_sampling_gap_s=round(worst_gap, 4), shared_live_samples=len(distances),
                separation_units=dict(median=round(statistics.median(distances), 2),
                                      p95=round(distances[math.ceil(.95*len(distances))-1], 2),
                                      maximum=round(distances[-1], 2)) if distances else None)


if __name__ == '__main__':
    print(json.dumps(measure(Path(sys.argv[1])), indent=2))
