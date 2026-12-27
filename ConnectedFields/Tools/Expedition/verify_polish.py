"""Independently audit saved in-game pursuit samples and the four-client Harvest Tour."""
from collections import defaultdict
from itertools import pairwise
from pathlib import Path
import csv
import json
import math
import re

REVIEW = Path(__file__).resolve().parents[2] / 'Review/Expedition'
BASE = REVIEW / 'Polish'
PARTY = BASE / 'Local play'
TRIALS = BASE / 'Live routes'


def records(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def horizontal(p, q):
    return math.hypot(p[0] - q[0], p[2] - q[2])


def xyz(row, prefix=''):
    return tuple(float(row[prefix + (axis.upper() if prefix else axis)]) for axis in 'xyz')


def measure(path, samples):
    """Project samples onto the nearest trail segment, respecting the elevation at bends."""
    pieces = []
    total = 0.
    for a, b in pairwise(path):
        length = horizontal(a, b)
        delta = [y - x for x, y in zip(a, b)]
        pieces.append((a, delta, total, length))
        total += length
    result = []
    for point in samples:
        best = math.inf
        match = 0.
        for a, delta, start, length in pieces:
            along = sum((point[i] - a[i]) * delta[i] for i in (0, 2)) / length
            along = min(length, max(0., along))
            q = [v + d * along / length for v, d in zip(a, delta)]
            distance = horizontal(q, point)
            if distance < best:
                best = distance
                match = (start + along) / total if distance < 1350 and abs(q[1] - point[1]) < 900 else None
        result.append(match)
    return result


def audit_crossing(edge, path, samples, summary):
    # Test placement stops before the first recorded movement sample.
    assert samples and int(samples[-1]['frame']) == summary['stop']
    assert all(int(a['frame']) <= int(b['frame']) for a, b in pairwise(samples))
    assert all(s['room'] == s['monsterRoom'] == s['runs'] == '1' and
               min(int(s['hp']), int(s['monsterHP'])) > 0 for s in samples)
    hunter = [xyz(s) for s in samples]
    monster = [xyz(s, 'monster') for s in samples]
    h = measure(path, hunter)
    m = measure(path, monster)
    end = path[-1]
    assert horizontal(hunter[0], path[0]) < 1800 and horizontal(monster[0], path[0]) < 1500
    assert h[-1] is not None and h[-1] >= .96 and horizontal(hunter[-1], end) < 440
    assert abs(hunter[-1][1] - end[1]) < 450
    peak = max(v for v in m if v is not None)
    # Measure the monster's actual approach after the hunter reached the last stretch.
    gap = min(horizontal(p, end) for p, progress in zip(monster, h)
              if progress is not None and progress >= .93)
    assert peak >= .88 and gap < 1200, (edge, peak, gap)
    if edge == '10-3':
        assert horizontal(monster[-1], end) < 470 and abs(monster[-1][1] - end[1]) < 175
    return dict(samples=len(samples), nearest_exit=round(gap, 1),
                monster_fraction=round(peak, 3), final_hp=int(samples[-1]['hp']))


def pursuit():
    paths = {}
    for route in json.loads((REVIEW / 'Routes.json').read_text())['paths']:
        a, b = route['areas']
        if 0 in (a, b):
            continue
        paths[f'{a}-{b}'] = route['points']
        if (a, b) != (10, 3):
            paths[f'{b}-{a}'] = route['points'][::-1]
    assert len(paths) == 33
    passed, attempts = {}, []
    for file in sorted(TRIALS.glob('Run *.jsonl'), key=lambda p: int(p.stem.split()[1])):
        run = int(file.stem.split()[1])
        phases = defaultdict(list)
        with file.with_suffix('.csv').open(newline='') as fp:
            for row in csv.DictReader(fp):
                phases[row['phase']].append(row)
        for summary in records(file):
            key = summary['edge']
            assert key in paths
            row = dict(run=run, edge=key, result=summary['result'])
            # The original descent used horizontal distance alone. Require the lower landing.
            if key == '10-3' and run <= 3:
                row['result'] = 'superseded drop test'
            if row['result'] == 'followed':
                row.update(audit_crossing(key, paths[key], phases[key], summary))
                passed[key] = row
            attempts.append(row)
    return dict(directions=len(paths), followed=len(passed),
                final_build=sum(r['run'] >= 5 for r in passed.values()),
                missing=sorted(paths.keys() - passed.keys()), best_available=list(passed.values()),
                attempts=attempts)


def local_tour():
    players = ('HunterA', 'HunterB', 'Kira', 'Rook')
    groups = defaultdict(list)
    for row in records(PARTY / 'Party positions.jsonl'):
        groups[row['step']].append(row)
    assert set(groups) == {'Camp', 'Downhill', 'Pass', 'Separated', 'Delivery approach', 'Host pursued'}
    for step, rows in groups.items():
        assert sorted(r['client'] for r in rows) == sorted(r['slot'] for r in rows) == [0, 1, 2, 3]
        for row in rows:
            assert len(row['players']) == 4
            assert all(p[3] == 1 and p[4] > 0 for p in row['players'])
            assert row['owner'] == 0 and row['runs'] == int(row['client'] == 0)
    finish = groups['Host pursued']
    assert all(r['monster'] == finish[0]['monster'] for r in finish)
    for row in finish:
        assert horizontal(row['players'][0], row['monster']) < 500
        assert horizontal(row['players'][0], row['players'][2]) > 18000
    for i, name in enumerate(players):
        log = (PARTY / f'{name}.txt').read_text()
        assert 'hub server list requests out: 0' in log and '[exit] code 0' in log
        assert log.rindex('context: town') > log.rindex('context: hunt')
        assert bool(re.search(r'\[(guide|shoulder|rejoin)\]', log)) == (i == 0)
        if i == 0:
            assert 'hosting, 3 player(s) joined' in log
        else:
            assert 'state: connected' in log
        commands = (PARTY / f'{name} controls.txt').read_text().splitlines()
        assert all(re.fullmatch(r'(?:[ABXRY]|ZL|DOWN|UP|LEFT|RIGHT|STICK_[A-Z]+|shot|fps|frame|peek|sdlquit)(?: [^\n]+)?', cmd)
                   for cmd in commands if cmd.strip())
        for tag in ['Camp', 'Rewards', 'Regroup']:
            assert (PARTY / f'{tag}{i}.png').stat().st_size > 10000
    return dict(steps=list(groups), client_samples=sum(map(len, groups.values())),
                hunters_per_sample=4, room=1, monster_owner='HunterA', final_monster=finish[0]['monster'],
                clean_returns=4)


if __name__ == '__main__':
    result = dict(pursuit=pursuit(), local_tour=local_tour())
    (BASE / 'Live checks.json').write_text(json.dumps(result, indent=2) + '\n')
    trials = result['pursuit']
    print('Live pursuit directions:', trials['followed'], 'of', trials['directions'],
          'on final build:', trials['final_build'])
    print('Four-player tour:', result['local_tour'])
    assert not trials['missing'], trials['missing']
    assert trials['final_build'] == trials['directions'], 'Incomplete coverage on the installed build'
