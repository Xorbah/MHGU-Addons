"""Measure a mixed-party Great Maccao clear from isolated game and relay logs."""
import csv
import json
import re
import sys
from pathlib import Path


def measure(root):
    players = sorted(root.glob('p[1-4]/log.txt'))
    n = len(players)
    if n not in (3, 4):
        raise ValueError('Expected three or four local clients')
    stats = [dict(zero=None, faint_count=0, crossings=[], positive_after_zero=0,
                  min_live_hp=65535, last_hp=None, start_hp=None, last_area=None)
             for _ in players]
    live, shared, match, maxgap = [False]*n, 0, 0, 0
    last, start = None, None
    mismatch, longest, home = None, 0, None
    with (root/'pair.jsonl').open() as f:
        for line in f:
            t, *views = json.loads(line)
            if len(views) != n:
                raise ValueError('Wrong number of clients in recording')
            if last is not None:
                maxgap = max(maxgap, t-last)
            last = t
            if all(s['zero'] is not None for s in stats) and home is None:
                if all(len(v['players']) == n and
                       v['players'].get(str(v['slot']), {}).get('area') == 0 and
                       not any(m['id'] == 85 for m in v['enemies'].values())
                       for v in views):
                    home = t
            hp = []
            for i, view in enumerate(views):
                h = view['players'].get(str(view['slot']))
                m = next((m for m in view['enemies'].values() if m['id'] == 85), None)
                if not m or not h or h['area'] == 255 or m['hp'] >= 100000:
                    continue
                s = stats[i]
                if not s['start_hp']:
                    if not m['hp']:
                        continue
                    s['start_hp'] = m['hp']
                    if start is None:
                        start = t
                if h['hp']:
                    s['min_live_hp'] = min(h['hp'], s['min_live_hp'])
                elif live[i] and s['zero'] is None:
                    s['faint_count'] += 1
                live[i] = bool(h['hp'])
                hp.append(m['hp'])
                if m['area'] != s['last_area']:
                    s['crossings'].append([round(t-start, 3), m['area'], m['hp']])
                    s['last_area'] = m['area']
                if m['hp'] == 0 and s['zero'] is None:
                    s['zero'] = round(t-start, 4)
                    s['death_action'] = m['act']
                elif m['hp'] and s['zero'] is not None:
                    s['positive_after_zero'] += 1
                s['last_hp'] = m['hp']
            if len(hp) != n or len(set(hp)) == 1:
                mismatch = None
            elif mismatch is None:
                mismatch = t
            else:
                longest = max(longest, t-mismatch)
            if len(hp) == n and any(hp):
                shared += 1
                match += len(set(hp)) == 1
    relay = (root/'relay.log').read_text().splitlines()
    times, drops = {}, {}
    for i in range(2, n+1):
        lines = [l.split() for l in relay if len(l.split()) > 2 and l.split()[1] == str(i)]
        onset = next(float(l[0]) for l in lines if l[2:5] == ['delay','950','65'])
        end = next(float(l[0]) for l in lines if float(l[0]) > onset and l[2:5] == ['delay','0','0'])
        times[i] = [onset, end]
        drops[i] = sum(l[2] == 'burst_drop' and onset <= float(l[0]) <= end for l in lines)
        if not any(l[2:] == ['burst_ms','950','3100'] for l in lines):
            raise ValueError('Blackout profile missing')
        if not drops[i] or (home is not None and not onset < home < end):
            raise ValueError('Missing congestion evidence through hub return')
        if any(l[2] in ('connected','stream','cut') and onset < float(l[0]) < end for l in lines):
            raise ValueError('Connection changed during hunt')
    delays = {}
    with (root/'timings.csv').open() as f:
        for row in csv.DictReader(f):
            i = int(row['guest'])
            if i not in times or not times[i][0] < float(row['start']) < times[i][1]:
                continue
            key = f"{i}-{row['protocol']}-{row['direction']}"
            bucket = delays.setdefault(key, [0, 0])
            bucket[0] += 1
            bucket[1] += float(row['actual_ms'])
    for i, file in enumerate(players):
        log = file.read_text(errors='replace')
        if not re.search(rf'quest 10106, {n} hunter', log):
            raise ValueError(f'Wrong quest or party on peer {i+1}')
        stats[i]['releases'] = log.count('[gb-link] sent slot=')
        stats[i]['impacts'] = log.count('[gb-link] local impact')
        stats[i]['route'] = [l for l in log.splitlines() if l.startswith('[gb-route]')]
    zero = [s['zero'] for s in stats]
    return dict(clients=stats, longest_observed_mismatch_s=round(longest, 4),
                full_hub_after_spawn_s=round(home-start, 4) if home is not None else None,
                seconds_of_congestion=round(min(t[1] for t in times.values()) -
                max(t[0] for t in times.values()), 3), udp_blackout_drops=drops,
                packet_counts_and_mean_ms={k:[c, round(total/c, 2)] for k,(c,total) in delays.items()},
                live_samples=shared, identical_hp_samples=match, longest_sample_gap=round(maxgap,4),
                first_zero_spread=round(max(zero)-min(zero),4) if None not in zero else None)


if __name__ == '__main__':
    print(json.dumps(measure(Path(sys.argv[1])), indent=2))
