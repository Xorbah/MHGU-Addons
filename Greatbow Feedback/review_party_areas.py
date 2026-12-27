"""Audit Greatbow effect visibility on a recorded mixed-party LAN hunt.

Run on an isolated local_pair trial directory. Keep the existing review_mixed
counts for comparison. An observer outside the impact area should receive
a confirmation but should not present an effect, even on returning.
"""
from collections import defaultdict, Counter
from pathlib import Path
import json
import re
import sys

from review_mixed import mixed


def audit(root):
    paths = sorted(root.glob('p[1-4]/log.txt'))
    logs = {int(p.parent.name[1]): p.read_text(errors='replace').splitlines() for p in paths}
    if len(logs) not in (3, 4) or set(logs) != set(range(1, len(logs)+1)):
        raise ValueError('Expected three or four consecutive local mixed-party logs')
    owners = {}
    contacts, effects, blocked = defaultdict(list), defaultdict(list), []
    routes = {}
    for peer, lines in logs.items():
        routes[peer] = [line for line in lines if line.startswith('[gb-route]')]
        for line in lines:
            point = re.match(r'\[gb-link\] point slot=(\d+) shot=(\d+) area=(\d+)', line)
            if point:
                slot, shot, area = map(int, point.groups())
                owners[slot, shot] = peer, area
            if not line.startswith('[gb-fx] '):
                continue
            kind = line.split()[1]
            row = {k: int(v) for k, v in re.findall(r'(\w+)=(\d+)', line)}
            row.update(peer=peer, kind=kind)
            key = row['slot'], row['shot'], peer
            if kind == 'contact':
                contacts[key].append(row)
            elif kind in ('native', 'anchored', 'late'):
                effects[key].append(row)
            elif kind == 'outside':
                blocked.append(row)
    checks = []
    result = mixed(root, party_size=len(logs))
    for event in result['impacts']:
        key = event['slot'], event['shot']
        local = [e for e in event['events'] if e['kind'] == 'local impact']
        if not local:
            continue
        owner, area = owners.get(key, (local[0]['peer'], None))
        for peer in sorted(set(logs) - {owner}):
            seen = contacts[key + (peer,)]
            calls = effects[key + (peer,)]
            expected = int(seen[0]['observer'] == area) if seen and area else None
            valid = (len(local) == 1 and len(seen) == 1 and expected == len(calls) and
                     all(e['observer'] == e['contact'] == e['shooter'] == e['target_area'] == area
                         for e in calls))
            checks.append(dict(slot=key[0], shot=key[1], peer=peer, area=area,
                               contact=seen, effects=calls, expected=expected, valid=valid))
    checked = {(r['slot'], r['shot'], r['peer']) for r in checks}
    unmatched = sorted((set(effects) | set(contacts)) - checked)
    moves, deaths = defaultdict(list), {}
    prev = {}
    with (root/'pair.jsonl').open() as recording:
        for line in recording:
            if not line.endswith('\n'):
                break
            ts, *views = json.loads(line)
            for i, v in enumerate(views, 1):
                m = next((m for m in v['enemies'].values() if m['id'] == 85 and m['hp'] < 100000), None)
                if not m:
                    continue
                if prev.get(i) != m['area']:
                    moves[i].append(dict(time=ts, area=m['area'], hp=m['hp']))
                    prev[i] = m['area']
                if not m['hp']:
                    deaths.setdefault(i, dict(time=ts, area=m['area'], action=m['act']))
    drops = Counter()
    for line in (root/'relay.log').read_text().splitlines():
        fields = line.split()
        if len(fields) > 2 and fields[2] == 'burst_drop':
            drops[fields[1]] += 1
    return dict(routes=routes, drops=drops, movements=moves, deaths=deaths,
                calls=checks, suppressed=blocked, unmatched=unmatched,
                passed=bool(checks) and not unmatched and all(c['valid'] for c in checks),
                mixed=result)


if __name__ == '__main__':
    print(json.dumps(audit(Path(sys.argv[1])), indent=2))
