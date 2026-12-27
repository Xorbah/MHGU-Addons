"""Review a local_delay.py run. Read only local trial files, never a live save."""
from collections import defaultdict
import csv
from contextlib import ExitStack
from itertools import chain
from math import ceil
import json
from pathlib import Path
import re
from statistics import median
import sys


def delays(root):
    samples = defaultdict(list)
    with (root/'timings.csv').open() as stream:
        for r in csv.DictReader(stream):
            if not r['bytes'] or not int(r['requested_ms']):
                continue
            key = (int(r['guest']), r['protocol'], r['direction'], int(r['requested_ms']))
            samples[key].append(float(r['actual_ms']))
    return [dict(guest=i, protocol=proto, direction=way, requested_ms=ms,
                 samples=len(v), median_ms=round(median(v), 2),
                 p95_ms=sorted(v)[ceil(.95*len(v))-1])
            for (i, proto, way, ms), v in sorted(samples.items())]


def review(root):
    relay = (root/'relay.log').read_text().splitlines()
    # A relay failure ends network coverage even when both games keep running.
    # Use the final forwarded packet as a conservative upper bound for scoring.
    cutoff = None
    if 'Traceback (most recent call last):' in relay:
        with (root/'timings.csv').open() as stream:
            cutoff = max(float(r['start'])+float(r['actual_ms'])/1000 for r in csv.DictReader(stream))
        relay = relay[:relay.index('Traceback (most recent call last):')] + [relay[-1].split(':')[0]]
    cuts = [(float(x.split()[0]), int(x.split()[1])) for x in relay if x.endswith(' cut')]
    events = defaultdict(list)
    queued = {}
    bindings = {}
    keyed = set()
    unmatched = set()
    deliveries = defaultdict(int)
    members = sorted(int(p.name[1:]) for p in root.glob('p[1-4]') if p.is_dir())
    logs = {}
    for i in members:
        lines = (root/f'p{i}'/'log.txt').read_text(errors='replace').splitlines()
        logs[i] = [l for l in lines if (l.startswith(('[gb-link]', '[exit]', '[hitsync]'))
                   and 'so far' not in l) or (l.startswith('[ldn]') and
                   any(w in l for w in ('joined', 'UDP', 'left (', 'lost', 'disconnect',
                                         'connection to the host ended', 'no packets')))]
        for line in logs[i]:
            m = re.match(r'\[gb-link\] plant slot=(\d+) shot=(\d+) key=(\d+)',line)
            if m and int(m[3]):
                keyed.add((int(m[1]),int(m[2])))
            m = re.match(r'\[gb-link\] bound slot=(\d+) shot=(\d+) native=(\d+) skipped=(\d+) key=(\d+) at=(\d+)',line)
            if m:
                slot, shot, native, skipped, plant, at = map(int,m.groups())
                bindings[i,slot,native] = dict(peer=i,slot=slot,shot=shot,native=native,
                                               skipped=skipped,plant=plant,at=at)
                for key,q in queued.items():
                    if key[:2]!=(i,slot) or q['status']!='unresolved':
                        continue
                    if key[2]==shot:
                        q.update(status='promoted',waited_ms=at-q['received_ms'])
                    elif key[2]<shot:
                        q.update(status='skipped')
            m = re.fullmatch(r'\[gb-link\] (local impact|confirmed|matched impact|late impact|anchored impact|withheld impact) slot=(\d+) shot=(\d+)(?: target=(\d+))?(?: at=\d+)?', line)
            if m:
                kind, slot, shot, target = m.groups()
                events[int(slot), int(shot)].append(dict(peer=i, kind=kind, target=target))
            m = re.match(r'\[gb-link\] (queued|promoted|expired|rejected|apply|confirmed|matched impact|late impact|anchored impact) slot=(\d+) shot=(\d+)\b', line)
            if m:
                kind, slot, shot = m.groups()
                key = i, int(slot), int(shot)
                fields = {k:int(v) for k,v in re.findall(r'(\w+)=(\d+)',line)}
                if kind == 'queued':
                    q = queued.setdefault(key, dict(peer=i, slot=int(slot), shot=int(shot),
                                          lead=int(shot)-fields['count'], status='unresolved',
                                          received_ms=fields['at']))
                    if q['status']=='expired':
                        q['requeued_after_expiry'] = True
                    if fields['kind']==2:
                        q['contact_lead'] = int(shot)-fields['count']
                elif kind in ('promoted','expired') and key in queued:
                    queued[key].update(status=kind, waited_ms=fields['waited'])
                elif kind in ('apply','confirmed','matched impact','late impact','anchored impact'):
                    deliveries[key + ('effect' if kind.endswith('impact') else kind,)] += 1
    stages = {}
    owners = {}
    host = None
    solo = {}
    lost = {}
    with ExitStack() as stack:
        streams = [stack.enter_context((root/name).open()) for name in
                   ('pair.jsonl', 'remaining.jsonl') if (root/name).exists()]
        for line in chain.from_iterable(streams):
            if not line.endswith('\n'):
                continue
            ts, *states = json.loads(line)
            for i, state in enumerate(states, 1):
                slot = state['slot']
                a = state['players'].get(str(slot))
                if not a or not a['bound'] or 'counts' not in state:
                    continue
                if (cutoff and ts > cutoff) or any(i == c and ts >= at for at,c in cuts):
                    if len(state['players'])==1:
                        rec = solo.setdefault(i, dict(start=ts, first_count=a['shots']))
                        rec.update(last_count=a['shots'],last_action=a['act'],last_phase=a['phase'])
                for at, removed in cuts:
                    if ts >= at and i != removed and len(state['players']) == len(members)-1:
                        lost.setdefault(i,round(ts-at,3))
            if cutoff and ts > cutoff:
                continue
            connected = tuple(i for i in members if not any(i == c and ts >= at for at,c in cuts))
            if not connected:
                break
            stage = stages.setdefault(connected, dict(start=ts, clients={}, arrows={}))
            stage['end'] = ts
            for i in connected:
                state = states[i-1]
                if 'counts' not in state:
                    continue
                slot = state['slot']
                local = state['players'].get(str(slot))
                if not local:
                    continue
                # The host can carry a different weapon in a mixed party.
                if slot == 0 and len(state['players']) == len(members):
                    host = i
                greatbow = local['bound'] and local['gear'][0] == 26
                if greatbow:
                    owners.setdefault(slot, i)
                client = stage['clients'].setdefault(i, dict(slot=slot, samples=0, max_drift=0,
                    gear=local['gear'], max_draw_tick=0, monster_hp=None, first_count=local['shots']))
                if greatbow and local['phase'] in (2, 3) and local['act']==[16,2]:
                    client['samples'] += 1
                    drift = sum((local['pos'][j]-local['anchor'][j])**2 for j in (0,2))**.5
                    client['max_drift'] = max(client['max_drift'], drift)
                    if local['phase']==2:
                        client['max_draw_tick'] = max(client['max_draw_tick'],local['tick'])
                client.update(last_count=local['shots'],last_action=local['act'],last_phase=local['phase'])
                for en in state['enemies'].values():
                    if en['id']==85:
                        client['monster_hp']=en['hp']
                for s, a in state['players'].items():
                    if not a['bound'] or a['gear'][0]!=26 or not a.get('shot_power'):
                        continue
                    key = int(s), a['shots']
                    if int(s)!=slot:
                        binding = bindings.get((i,int(s),a['shots']))
                        if binding:
                            key = int(s),binding['shot']
                        elif key in keyed:
                            unmatched.add((i,int(s),a['shots']))
                            continue
                    arrow = stage['arrows'].setdefault(key, {})
                    item = arrow.setdefault(i,dict(first=round(ts-stage['start'],3), initial=a['shot_power']))
                    item['final'] = a['shot_power']
    summary = []
    for connected, stage in stages.items():
        shots = []
        for (slot, n), views in stage.pop('arrows').items():
            owner = owners.get(slot)
            if owner not in connected or owner not in stage['clients']:
                continue
            if n <= stage['clients'][owner]['first_count']:
                continue
            match = set(views)==set(connected) and len({tuple(v['final']) for v in views.values()})==1
            shots.append(dict(slot=slot,shot=n,owner=owner,views=views,match=match))
        last_owner_shot=max((a['views'][a['owner']]['first'] for a in shots
                             if a['owner'] in a['views']), default=0)
        summary.append(dict(connected=connected, **stage, shots=shots,
                            observed_after_last_release_s=round(stage['end']-stage['start']-last_owner_shot,3),
                            missing=sum(set(a['views'])!=set(connected) for a in shots),
                            different=sum(set(a['views'])==set(connected) and not a['match'] for a in shots),
                            matched=sum(s['match'] for s in shots), total=len(shots)))
    impacts = [dict(slot=slot,shot=n,owner=owners.get(slot),events=v)
               for (slot,n),v in sorted(events.items())]
    result = dict(network=delays(root), relay=relay, stages=summary, impacts=impacts,
                  removed_after_seconds=lost, solo=solo, evidence=logs)
    result['queue'] = list(queued.values())
    result['bindings'] = list(bindings.values())
    result['unmatched_native'] = sorted(unmatched)
    result['duplicate_events'] = [dict(peer=i,slot=slot,shot=shot,kind=event,count=n)
                                  for (i,slot,shot,event),n in deliveries.items() if n>1]
    # The native damage reports also include non-Greatarrow attacks. Check
    # report IDs independently of the auxiliary release/impact counters.
    reports = defaultdict(list)
    copies = []
    for line in logs.get(host if host is not None else owners.get(0), []):
        m = re.match(r"\[hitsync\] report (\d+) from slot (\d+) applied: monster (\d+), damage (\d+)", line)
        if m:
            number, slot, monster, damage = map(int,m.groups())
            reports[slot, number].append([monster, damage])
        m = re.match(r"\[hitsync\] slot (\d+)'s copy (hit|shot) monster (\d+): damage (\d+), ignored", line)
        if m:
            slot, kind, monster, damage = m.groups()
            copies.append(dict(slot=int(slot),kind=kind,monster=int(monster),damage=int(damage)))
    result['host_damage'] = dict(applied=sum(map(len,reports.values())),
                                 total=sum(hit[1] for hits in reports.values() for hit in hits),
                                 ignored_copies=copies,
                                 repeated_reports=[dict(slot=i,report=n,hits=hits)
                                                   for (i,n),hits in reports.items() if len(hits)>1])
    tagged = defaultdict(list)
    for line in relay:
        if ' contact ' in line:
            when, guest, _, proto, way, slot, shot, ms = line.split()
            tagged[int(guest),proto,way,int(ms)].append((float(when), (int(slot),int(shot))))
    if tagged:
        with (root/'timings.csv').open() as f:
            for row in csv.DictReader(f):
                key=(int(row['guest']),row['protocol'],row['direction'],int(row['requested_ms']))
                # The diagnostic log time is taken just after queue entry.
                for stamp, shot in tagged.get(key, ()):
                    if abs(stamp-float(row['start'])) < .0005:
                        for event in impacts:
                            if (event['slot'],event['shot'])==shot:
                                event['relay_ms']=float(row['actual_ms'])
                                event['direction']=key[2]
                                event.setdefault('relay_legs', []).append(dict(
                                    guest=key[0],direction=key[2],actual_ms=float(row['actual_ms'])))
    if cutoff:
        result['relay_failure_cutoff']=cutoff
    if (root/'cut-state.json').exists():
        cut=json.loads((root/'cut-state.json').read_text())
        result['cut_snapshot']=[dict(slot=v['slot'],phase=v['players']['2']['phase'],
                                     tick=v['players']['2']['tick']) for v in cut['views']]
    return result


if __name__ == '__main__':
    print(json.dumps(review(Path(sys.argv[1])), indent=2))
