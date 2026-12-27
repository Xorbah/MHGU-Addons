"""Cross-check actual equipped weapons, guest reports and one effect per observer."""
from collections import Counter
import json
from pathlib import Path
import re
import sys

from review_latency import review


def mixed(root, target=85, party_size=4):
    result = review(root)
    windows, players, actions = [], {}, Counter()
    for line in (root/'pair.jsonl').open():
        if not line.endswith('\n'):
            break
        ts, *states = json.loads(line)
        here = []
        for i, state in enumerate(states, 1):
            slot = state['slot']
            actor = state['players'].get(str(slot))
            if not actor or len(state['players']) != party_size:
                continue
            enemy = next((m for m in state['enemies'].values() if m['id'] == target), None)
            # During area load the unsigned HP field can contain a -1 sentinel.
            if not enemy or enemy['hp'] == 0xffffffff:
                continue
            p = players.setdefault(i, dict(slot=slot, gear=actor['gear'], start_hp=enemy['hp']))
            if (p['slot'], p['gear']) != (slot, actor['gear']):
                raise ValueError('Party changed during the encounter')
            p['end_hp'] = enemy['hp']
            if actor['area'] and actor['area'] == enemy['area'] and enemy['hp'] > 0:
                here.append(actor['area'])
                if actor['act'][0] == 16:
                    actions[i] += 1
        if len(here) == party_size and len(set(here)) == 1:
            if not windows or ts-windows[-1][1] > 1 or windows[-1][2] != here[0]:
                windows.append([ts, ts, here[0]])
            windows[-1][1] = ts
    host = (root/'p1/log.txt').read_text(errors='replace')
    reports = re.findall(r'\[hitsync\] report (\d+) from slot (\d+) applied: monster (\d+), damage (\d+)', host)
    for i, p in players.items():
        p['weapon_action_samples'] = actions[i]
        p['guest_reports'] = [dict(number=int(n), target=int(t), damage=int(d))
                              for n,s,t,d in reports if int(s) == p['slot']]
    checks = []
    for shot in result['impacts']:
        events = shot['events']
        owners = {e['peer'] for e in events if e['kind'] == 'local impact'}
        for peer in set(range(1,party_size+1)) - owners:
            seen = [e for e in events if e['peer'] == peer]
            effects = [e['kind'] for e in seen if e['kind'] in
                       ('matched impact', 'late impact', 'anchored impact')]
            if owners or effects:
                checks.append(dict(slot=shot['slot'], shot=shot['shot'], peer=peer,
                                   confirmed=sum(e['kind']=='confirmed' for e in seen),
                                   effects=effects, expected=int(bool(owners))))
    result.update(party=players, shared_windows=windows, effect_checks=checks,
                  shared_seconds=round(sum(b-a for a,b,_ in windows), 3))
    return result


if __name__ == '__main__':
    print(json.dumps(mixed(Path(sys.argv[1])), indent=2))
