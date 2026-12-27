"""Summarize local two-client Greatbow trial. No game process or saves needed."""
import json
import math
import re
import sys
from pathlib import Path


def compare_ring(snapshot):
    """Pair each hunter's last four native projectile records by shot number."""
    rows = []
    for slot, (host, guest) in enumerate(zip(*snapshot['peers'])):
        first = max(1, max(host[0], guest[0]) - 3)
        for n in range(first, min(host[0], guest[0]) + 1):
            a, b = (side[1][(n - 1) % 4] for side in (host, guest))
            if not a[0] or not b[0]:
                continue
            rows.append(dict(slot=slot, shot=n, host_motion=a[1], guest_motion=b[1],
                             match=a[1:] == b[1:]))
    return rows


def aimed_idle_windows(rows):
    """Measure continuous remote aimed idle while the owner is already idle."""
    windows = []
    for slot in (0, 1):
        window = None
        for ts, host, guest in rows:
            owner, peer = (host, guest) if slot == 0 else (guest, host)
            a, b = (side.get('players', {}).get(str(slot)) for side in (owner, peer))
            if not (a and b and a['bound'] and b['bound'] and a['gear'] == b['gear']
                    and a['gear'][0] == 26 and a['shots'] and a['shots'] == b['shots']
                    and not a['phase'] and not b['phase']
                    and a['act'] == [1, 0] and b['act'] == [16, 12]):
                window = None
                continue
            if not window or window['shot'] != a['shots'] or ts - last > 0.25:
                start = ts
                window = dict(slot=slot, shot=a['shots'], seconds=0)
                windows.append(window)
            last = ts
            window['seconds'] = round(ts - start, 3)
    return windows


def review(root):
    with (root / 'pair.jsonl').open() as stream:
        rows = [json.loads(line) for line in stream if line.endswith('\n')]
    start = rows[0][0]
    ring = json.loads((root / 'combat-ring.json').read_text())
    result = dict(ring=compare_ring(ring), clients=[])
    recovery = root / 'host-recovery.json'
    if recovery.exists():
        solo = [s['players']['0'] for _, s in json.loads(recovery.read_text())]
        result['after_guest_left'] = dict(first_shot_count=solo[0]['shots'],
            last_shot_count=solo[-1]['shots'], phases=list(dict.fromkeys(a['phase'] for a in solo)),
            ended_idle=solo[-1]['phase'] == 0 and solo[-1]['act'] == [1, 0])
    for side in (1, 2):
        anchors = []
        contacts = []
        shots = {}
        hp = None
        hp_changes = []
        prior = 0
        ticks = 0
        for row in rows:
            ts, state = round(row[0] - start, 3), row[side]
            if 'counts' not in state or state['slot'] != side - 1:
                continue
            enemy = next((e for e in state['enemies'].values() if e['id'] == 85), None)
            new_hp = enemy['hp'] if enemy else None
            if new_hp is not None and new_hp != hp:
                hp_changes.append([ts, new_hp])
            if state['counts'][3] > prior:
                contacts.append(dict(seconds=ts, hp_before=hp, hp_at_sample=new_hp,
                                     power=state['power']))
            prior = state['counts'][3]
            hp = new_hp
            for slot, a in state['players'].items():
                if not a['bound'] or a['gear'][0] != 26:
                    continue
                if int(slot) == side - 1 and a['phase'] in (2, 3) and a['act'] == [16, 2]:
                    anchors.append(math.hypot(*(a['pos'][k] - a['anchor'][k] for k in (0, 2))))
                    if a['phase'] == 2:
                        ticks = max(ticks, a['tick'])
                if a['shots']:
                    key = (slot, a['shots'])
                    shot = shots.setdefault(key, dict(slot=int(slot), shot=a['shots'],
                        seconds=ts, area=a['area'], cycle_motion=a['motion'], wake_seen=False))
                    if a.get('shot_power'):
                        shot.setdefault('initial_power',a['shot_power'])
                        shot['settled_power']=a['shot_power']
                    if a['phase'] == 4 and a['wake']:
                        shot['wake_seen'] = True
        log = (root / f'p{side}' / 'log.txt').read_text(errors='replace').splitlines()
        evidence = [line for line in log if line.startswith(('[gb-link]', '[shotpos]', '[exit]')) or
                    (line.startswith('[ldn]') and any(w in line for w in
                     ('joined from', 'joined 127.', 'left (', 'packets go by UDP'))) or
                    (line.startswith('[hitsync]') and 'so far' not in line)]
        totals = [line for line in log if line.startswith('[hitsync]') and 'so far' in line]
        if totals:
            evidence.append(totals[-1])
        corrections = []
        for line in evidence:
            change = re.fullmatch(r'\[gb-link\] apply slot=(\d+) shot=(\d+) predicted=(\d+) shooter=(\d+)',line)
            if change:
                slot, number, prediction, shooter = map(int,change.groups())
                if prediction != shooter:
                    corrections.append(dict(slot=slot, shot=number, prediction=prediction,
                                            shooter=shooter))
        result['clients'].append(dict(side=side, draw_samples=len(anchors),
                max_horizontal_error=max(anchors, default=None), max_draw_tick=ticks,
                corrections=corrections,
                contacts=contacts, hp_changes=hp_changes, shots=list(shots.values()), evidence=evidence))
    a, b = result['clients']
    def identities(client):
        return {(s['slot'], s['shot']) for s in client['shots']}
    result['comparison'] = dict(
        same_shots=bool(a['shots']) and identities(a) == identities(b),
        matched_projectile_records=len(result['ring']),
        differing_projectile_records=sum(not r['match'] for r in result['ring']),
        same_final_hp=bool(a['hp_changes'] and b['hp_changes']) and
                      a['hp_changes'][-1][1] == b['hp_changes'][-1][1],
        local_draws_stationary=all(c['draw_samples'] and c['max_horizontal_error'] < 0.01
                                   for c in (a,b)))
    def powers(client):
        return {(s['slot'],s['shot']):s['settled_power'] for s in client['shots']
                if 'settled_power' in s}
    left,right=powers(a),powers(b)
    if left or right:
        result['comparison']['settled_pairs']=len(left.keys() & right.keys())
        result['comparison']['unmatched_or_different']=[
            dict(slot=k[0],shot=k[1],host=left.get(k),guest=right.get(k))
            for k in sorted(identities(a)|identities(b))
            if k not in left or k not in right or left[k]!=right[k]]
        result['comparison']['prediction_corrections']=sum(len(c['corrections']) for c in (a,b))
        result['remote_aimed_idle'] = aimed_idle_windows(rows)
        events = {}
        for c in (a,b):
            for line in c['evidence']:
                event = re.fullmatch(r'\[gb-link\] (local impact|withheld impact|matched impact|late impact|confirmed) slot=(\d+) shot=(\d+)(?: target=(\d+))?',line)
                if not event:
                    continue
                kind, slot, shot, target = event.groups()
                events.setdefault((int(slot),int(shot)),[]).append(
                    dict(side=c['side'],kind=kind,target=int(target) if target else None))
        result['impacts']=[dict(slot=k[0],shot=k[1],events=events[k]) for k in sorted(events)]
        for item in result['impacts']:
            owner = item['slot'] + 1
            local = {e['target'] for e in item['events']
                     if e['side'] == owner and e['kind'] == 'local impact'}
            confirmed = {e['target'] for e in item['events']
                         if e['side'] != owner and e['kind'] == 'confirmed'}
            item['confirmed_on_both'] = bool(local & confirmed)
            item['remote_effect_calls'] = sum(e['side'] != owner and
                e['kind'] in ('matched impact', 'late impact') for e in item['events'])
    return result


if __name__ == '__main__':
    print(json.dumps(review(Path(sys.argv[1])), indent=2))
