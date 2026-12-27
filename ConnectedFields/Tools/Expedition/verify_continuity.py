"""Recheck the measured pursuit and local hub records without starting MHGU."""
import csv
from itertools import groupby
import json
import math
from pathlib import Path
import re

review = Path(__file__).resolve().parents[2] / 'Review/Expedition/Continuity'


def samples(name):
    with (review / (name + '.csv')).open(newline='') as stream:
        return list(csv.DictReader(stream))


def trace(name):
    log = (review / (name + '.txt')).read_text()
    events = re.findall(r'\[field\] \d+ hunter (\d+) .*? monster (-?\d+) ', log)
    assert events and '[exit] code 0' in log
    changes = [[int(k) for k, _ in groupby(column) if k != '-1'] for column in zip(*events)]
    return dict(hunter=changes[0], monster=changes[1], logged_turns=log.count('[guide]'),
                logged_corrections=log.count('[shoulder]'))


def pursuit(name, destination, areas):
    rows = samples(name)
    result = trace(name)
    if name == 'East':
        assert result['hunter'] == areas + [0] and result['monster'][:3] == [1, 2, 4]
        end = (review / 'East.txt').read_text().split(' hp 0.000 ', 1)[1]
        assert re.search(r'hunter 0 -2738 385 8518 monster 4 .*? hp 1\.000 ', end, re.S)
        assert '[guide]' not in end and '[shoulder]' not in end
        result['recovered_at_camp'] = True
    else:
        assert result['hunter'] == areas and result['monster'][-1] == areas[-1], result
    assert result['logged_turns'] and all(r['room'] == r['monsterRoom'] == r['runs'] == '1' for r in rows)
    assert all(int(r['hp']) > 0 and int(r['monsterHP']) > 0 for r in rows)
    assert all(int(a['frame']) < int(b['frame']) for a, b in zip(rows, rows[1:]))
    gaps = []
    for row in rows:
        player = float(row['x']), float(row['z'])
        monster = float(row['monsterX']), float(row['monsterZ'])
        if math.dist(player, destination) < 600:
            gaps.append(math.dist(player, monster))
    assert gaps and min(gaps) < 1500, (name, gaps[:5])
    return dict(**result, samples=len(rows), room=1, nearest_at_landing=round(min(gaps), 2))


def local():
    host, guest = trace('Host'), trace('Guest')
    assert host['hunter'] == [0, 1, 2, 1, 0] and guest['hunter'] == [0]
    assert host['monster'] == guest['monster'] == [1, 2, 1]
    assert host['logged_turns'] and host['logged_corrections']
    assert not guest['logged_turns'] and not guest['logged_corrections']
    players, actors = samples('Local party'), samples('Large monster')
    for r in players + actors:
        assert r['slot'] == ('0' if r['client'] == 'host' else '1')
        assert r['hostRoom'] == r['guestRoom'] == '1'
        assert min(int(r['hostHP']), int(r['guestHP'])) > 0
    assert all(r['runsAI'] == ('1' if r['client'] == 'host' else '0') and r['owner'] == '0' for r in actors)
    distances = {}
    for stage in ['Camp', 'Regrouped']:
        a, b = [r for r in players + actors if r['stage'] == stage]
        assert a['client'] != b['client']
        distances[stage] = {}
        for hunter in ('host', 'guest'):
            diff = math.dist(*[[float(r[hunter + axis]) for axis in 'XYZ'] for r in (a, b)])
            assert diff < 2
            distances[stage][hunter] = round(diff, 2)
    for client in ('Host', 'Guest'):
        log = (review / (client + '.txt')).read_text()
        assert 'hub server list requests out: 0' in log
        assert log.rindex('context: town') > log.rindex('context: hunt')
        controls = (review / (client + ' controls.txt')).read_text().splitlines()
        assert all(re.match(r'^(?:[ABXRY]|ZL|DOWN|LEFT|RIGHT|STICK_[A-Z]+|shot|fps|sdlquit)\b', l) for l in controls)
    return dict(host=host, guest=guest, client_samples=len(players)+len(actors), room=1,
                stationary_position_differences=distances)


if __name__ == '__main__':
    results = {
        'scope': 'Live game samples. Positions use game units. Area labels come from the chart. The logs sample turns and corrections intermittently. Inspect the screenshots for delivery and quest results.',
        'north_first': pursuit('North first', (8900, -14300), [0, 1, 6]),
        'north_repeat': pursuit('North repeat', (8900, -14300), [0, 1, 6]),
        'east': pursuit('East', (29494, 2404), [0, 1, 2, 4]),
        'local_tour': local()
    }
    (review / 'Live checks.json').write_text(json.dumps(results, indent=2) + '\n')
    print(json.dumps(results, indent=2))
