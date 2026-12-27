"""Cross-check a four-Greatbow recording against the relay and native records."""
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path
import re
import sys

from review_latency import review
from review_salvo import combat


def network_windows(root, relay, start, end):
    changes, drops = defaultdict(list), []
    for line in relay:
        fields = line.split()
        if len(fields) < 4:
            continue
        if fields[2] == 'loss_bp':
            changes[int(fields[1])].append((float(fields[0]), int(fields[3])))
        elif fields[2] == 'dropped':
            drops.append((float(fields[0]), int(fields[1]), fields[4]))
    # Exclude hub traffic and teardown. Count actual deliveries and losses
    # independently in both directions, using each guest's own config time.
    windows = []
    for guest, timeline in sorted(changes.items()):
        for j, (at, bp) in enumerate(timeline):
            stop = timeline[j+1][0] if j+1 < len(timeline) else end
            if stop <= start or at >= end:
                continue
            windows.append(dict(guest=guest, start=max(start,at), end=min(end,stop),
                                loss_bp=bp, up=[0,0], down=[0,0]))
    def count(t, guest, way, lost):
        for w in windows:
            if guest == w['guest'] and w['start'] <= t < w['end']:
                w[way][lost] += 1
                return
    for row in drops:
        count(*row,1)
    with (root/'timings.csv').open() as f:
        for row in csv.DictReader(f):
            if row['protocol']=='udp':
                count(float(row['start']),int(row['guest']),row['direction'],0)
    return windows


def observe(root):
    owners, routes, deaths, released = {}, defaultdict(list), [], {}
    down, last, hp = {}, {}, {}
    with (root/'pair.jsonl').open() as stream:
        for line in stream:
            if not line.endswith('\n'):
                continue
            t,*peers=json.loads(line)
            if len(peers)!=4:
                raise ValueError('Expected four clients')
            local=[v['players'].get(str(v['slot'])) for v in peers]
            for i,(v,a) in enumerate(zip(peers,local),1):
                if not a or not a['bound'] or a['gear'][0]!=26 or a['area']==255:
                    continue
                slot=v['slot']
                if owners.setdefault(slot,i)!=i:
                    raise ValueError('A network slot changed owner')
                area=a['area']
                if not routes[i] or routes[i][-1]['area']!=area:
                    routes[i].append(dict(time=t,area=area))
                if not a['hp'] and last.get(i,0)>0 and area:
                    event=dict(peer=i,slot=slot,time=t,area=area,shot=a['shots'])
                    deaths.append(event)
                    down[i]=event
                last[i]=a['hp']
                if i in down and a['hp'] and not area:
                    down[i].setdefault('camp',t)
                if i in down and a['hp'] and area and 'camp' in down[i]:
                    down.pop(i)['returned']=t
                for m in v['enemies'].values():
                    if m['id']==85 and m['hp'] < 100000:
                        hp.setdefault(i,[m['hp'],0])[1]=m['hp']
                if a['shots'] and (slot,a['shots']) not in released:
                    released[slot,a['shots']]=dict(time=t,area=area,
                        observers_here=[j for j,p in enumerate(local,1)
                                        if j!=i and p and p['area']==area and p['hp']])
    return owners,routes,deaths,released,hp


def endurance(root):
    result=review(root)
    if 'relay_failure_cutoff' in result:
        raise RuntimeError('Incomplete relay recording')
    owners,routes,deaths,released,hp=observe(root)
    if set(owners)!=set(range(4)):
        raise ValueError('Missing Greatbow owner')
    stage=result['stages'][0]
    windows=network_windows(root,result['relay'],stage['start'],stage['end'])
    result['relay']=[s for s in result['relay'] if ' dropped ' not in s]
    plants,bindings={},Counter()
    for i,lines in result['evidence'].items():
        for line in lines:
            m=re.match(r'\[gb-link\] plant slot=(\d+) shot=(\d+) key=(\d+)',line)
            if m:
                slot,n,key=map(int,m.groups())
                if owners[slot]!=i:
                    raise ValueError('Unexpected owner')
                plants[slot,n]=key
            m=re.match(r'\[gb-link\] bound slot=(\d+) shot=(\d+) .* key=(\d+)',line)
            if m:
                slot,n,key=map(int,m.groups())
                bindings[slot,n,i,key]+=1
    effects={(s['slot'],s['shot']):s['events'] for s in result['impacts']}
    rows=[]
    for slot,n in sorted(set(plants)|set(released)):
        owner=owners[slot]
        key=plants.get((slot,n))
        sample=released.get((slot,n),{})
        events=effects.get((slot,n),[])
        hit=any(e['peer']==owner and e['kind']=='local impact' for e in events)
        for peer in sorted(set(owners.values())-{owner}):
            seen=bindings.pop((slot,n,peer,key),0)
            local=[e['kind'] for e in events if e['peer']==peer]
            fx=sum(k in ('anchored impact','late impact','matched impact') for k in local)
            rows.append(dict(slot=slot,shot=n,owner=owner,peer=peer,bindings=seen,
                             together=peer in sample.get('observers_here',[]),hit=hit,
                             confirmations=local.count('confirmed'),effects=fx,**sample))
    # Use the host-facing lane for a guest's release, or the receiving
    # guest's lane for a host shot. Window boundaries use the sampled launch.
    for r in rows:
        lane=r['owner'] if r['owner']!=owners[0] else r['peer']
        r['loss_bp']=next((w['loss_bp'] for w in windows if w['guest']==lane and
                           w['start']<=r.get('time',-1)<w['end']),None)
    phases=[]
    for bp in sorted({w['loss_bp'] for w in windows}):
        wset=[w for w in windows if w['loss_bp']==bp]
        subset=[s for s in rows if s['loss_bp']==bp]
        delivered,dropped=(sum(w[k][n] for w in wset for k in ('up','down')) for n in (0,1))
        phases.append(dict(loss_bp=bp,forwarded=delivered,dropped=dropped,
            releases=len({(s['slot'],s['shot']) for s in subset}),copies=len(subset),
            matched=sum(s['bindings']==1 for s in subset),
            effects=sum(s['effects'] for s in subset),
            expected_here=sum(s['hit'] and s['together'] for s in subset),
            effects_here=sum(s['effects'] for s in subset if s['hit'] and s['together'])))
    for e in deaths:
        if 'returned' in e:
            after=[s for s in rows if s['owner']==e['peer'] and s.get('time',0)>=e['returned']]
            if after:
                first=min(s['shot'] for s in after)
                e.update(next_shot=first,next_shot_matches=sum(
                    s['bindings']==1 for s in after if s['shot']==first))
    result.update(owners=owners,routes=routes,faints=deaths,monster_hp=hp,udp_windows=windows,
                  loss_phases=phases,
                  udp_counts=['forwarded','dropped'],copies=rows,
                  unexpected_bindings=[[*k,v] for k,v in bindings.items()],
                  combat=combat(root))
    ring=root/'combat-ring.json'
    if ring.exists():
        result['final_ring']=json.loads(ring.read_text())
    for name in ('volleys','quiet','offaxis'):
        inputs=root/f'{name}.jsonl'
        if inputs.is_file():
            result[name]=[json.loads(line) for line in inputs.read_text().splitlines() if line]
    return result


if __name__=='__main__':
    print(json.dumps(endurance(Path(sys.argv[1])),indent=2))
