"""Measure overlapping draws and owner releases in a four-client field trial."""
import json
from pathlib import Path
import re
import sys

from review_latency import review


def combat(root, monster=85):
    counts = {}
    simultaneous = []
    releases = []
    encounters = []
    last = None
    with (root / 'pair.jsonl').open() as stream:
        for line in stream:
            if not line.endswith('\n'):
                continue
            ts, *peers = json.loads(line)
            if len(peers) != 4:
                continue
            here, drawing = [], []
            for i, view in enumerate(peers, 1):
                slot = view['slot']
                pl = view['players'].get(str(slot))
                if not pl or not pl['bound'] or pl['gear'][0] != 26:
                    continue
                target = next((e for e in view['enemies'].values()
                               if e['id'] == monster and e['hp'] > 0 and
                               e['area'] == pl['area'] and pl['area'] > 0), None)
                n = pl['shots']
                if target:
                    here.append(i)
                    if pl['act'] == [16, 2] and pl['phase'] in (2, 3):
                        drawing.append(i)
                    if n > counts.get(i, n):
                        releases.append(dict(time=ts, peer=i, slot=slot, shot=n,
                                             area=pl['area'], hp=target['hp']))
                counts[i] = n
            if len(here) == 4:
                if last is None or ts-last > 1:
                    encounters.append([ts, ts])
                encounters[-1][1] = ts
                last = ts
            if len(drawing) == 4:
                if not simultaneous or ts-simultaneous[-1][1] > 1:
                    simultaneous.append([ts, ts])
                simultaneous[-1][1] = ts
    # Shortest observed interval containing a release from every hunter.
    best = None
    closest = []
    for j, first in enumerate(releases):
        shooters = set()
        for k, row in enumerate(releases[j:], j):
            if row['area'] != first['area']:
                break
            shooters.add(row['peer'])
            if len(shooters) == 4:
                span = round(row['time']-first['time'], 3)
                if best is None or span < best:
                    best = span
                    closest = releases[j:k+1]
                break
    overlaps = []
    catchups = []
    for i in range(1, 5):
        for line in (root/f'p{i}'/'log.txt').read_text(errors='replace').splitlines():
            catch = re.search(r'\[gb-link\] catchup slot=(\d+) shot=(\d+) tick=(\d+) key=(\d+)', line)
            if catch:
                slot, shot, tick, plant = map(int, catch.groups())
                catchups.append(dict(peer=i, slot=slot, shot=shot, tick=tick, plant=plant))
            match = re.search(r'\[gb-link\] overlap slot=(\d+) after=(\d+) tick=(\d+) phase=(\d+)', line)
            if match:
                slot, count, tick, phase = map(int, match.groups())
                overlaps.append(dict(observer=i, slot=slot, previous=count, tick=tick, phase=phase))
    return dict(monster=monster, releases=releases, all_present=encounters,
                all_drawing=simultaneous, fastest_four_seconds=best, closest_volley=closest,
                overlaps=overlaps, catchups=catchups)


if __name__ == '__main__':
    path = Path(sys.argv[1])
    print(json.dumps(dict(review(path), combat=combat(path)), indent=2))
