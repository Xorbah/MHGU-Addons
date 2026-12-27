"""Score two local Great Maccao hunts without merging reused shot or report IDs."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
import time

from review_latency import review


def health_summary(samples):
    """Compare simultaneous large-monster samples, never a missing actor or loading sentinel."""
    first_zero = [None, None]
    last = None
    paired = equal = 0
    gaps = []
    since = None
    peak = 0
    for ts, values in samples:
        for i, value in enumerate(values):
            if value == 0 and first_zero[i] is None:
                first_zero[i] = ts
        if None in values:
            continue
        paired += 1
        last = values
        if values[0] != values[1]:
            if since is None:
                since = ts
            peak = max(peak, abs(values[0] - values[1]))
        else:
            equal += 1
            if since is not None:
                gaps.append(dict(start=since, seconds=round(ts-since, 3), peak_hp=peak,
                                 at_recovery=values[0]))
                since, peak = None, 0
    both_zero = all(t is not None for t in first_zero)
    # One player may unload the monster before the other sees its death.
    # Keep that last simultaneous reading separate from the two death times.
    return dict(paired_samples=paired, equal_samples=equal, last_pair=last,
                first_zero=first_zero, both_zero=both_zero,
                zero_gap_seconds=round(abs(first_zero[1]-first_zero[0]), 3) if both_zero else None,
                recovered=gaps, outstanding_since=since)


def mark(root, name):
    """Call before departure and after rewards/save, with both clients running."""
    peers = []
    for p in (root/'p1', root/'p2'):
        save = p/'save/save_0/system'
        peers.append(dict(pid=(p/'test-pid.txt').read_text().strip(),
                          log=(p/'log.txt').stat().st_size,
                          save=hashlib.sha256(save.read_bytes()).hexdigest()))
    with (root/(name+'.json')).open('x') as f:
        json.dump(dict(monotonic=time.monotonic(), clock=time.perf_counter(),
                       wall=time.ctime(), peers=peers), f, indent=2)


def score(root, start, end, out):
    # The module can reuse slot, quest, shot and native report numbers.
    # Slice both clients at the same quest boundaries before matching anything.
    for idx, (a, b) in enumerate(zip(start['peers'], end['peers']), 1):
        p = 'p'+str(idx)
        (out/p).mkdir()
        with (root/p/'log.txt').open('rb') as log:
            log.seek(a['log'])
            (out/p/'log.txt').write_bytes(log.read(b['log']-a['log']))
    hp = [[], []]
    samples = []
    native = [{}, {}]
    locations = [[], []]
    with (root/'pair.jsonl').open() as src, (out/'pair.jsonl').open('w') as dest:
        for line in src:
            if not line.endswith('\n'):
                continue
            ts, *views = json.loads(line)
            if not start['monotonic'] <= ts < end['monotonic']:
                continue
            current = [None, None]
            for i, view in enumerate(views):
                actor = view['players'].get(str(view['slot']))
                if actor:
                    locations[i].append((ts, actor['area']))
                for slot, hunter in view['players'].items():
                    if hunter.get('shots') and hunter.get('shell') and hunter.get('shot_power'):
                        # A native launch alone cannot prove which owner ID
                        # it played. Report it separately from bound releases.
                        row = native[i].setdefault(int(slot), {})
                        row.setdefault(hunter['shots'], ts)
                for enemy in view['enemies'].values():
                    if enemy['id'] == 85 and 0 <= enemy['hp'] <= 1_000_000:
                        hp[i].append(enemy['hp'])
                        current[i] = enemy['hp']
            samples.append((ts, current))
            if any(e['id'] == 85 for v in views for e in v['enemies'].values()):
                dest.write(line)
    for file, sep in [('relay.log', ' '), ('timings.csv', ',')]:
        with (root/file).open() as src, (out/file).open('w') as dest:
            if file.endswith('csv'):
                dest.write(next(src))
            for line in src:
                if start['clock'] <= float(line.split(sep)[0]) < end['clock']:
                    dest.write(line)
    r = review(out)
    stage, = r['stages']
    drops = [s.split() for s in r['relay'] if ' burst_drop ' in s]
    bursts = Counter(int(s[5]) for s in drops)
    local = Counter()
    effects = Counter()
    confirmations = Counter()
    for group in r['impacts']:
        # Native collision and fallback effects only log the shot identity.
        targets = {e['target'] for e in group['events'] if e['kind'] == 'confirmed'}
        for event in group['events']:
            target = event['target']
            if target is None and len(targets) == 1:
                target = next(iter(targets))
            key = group['slot'], group['shot'], target
            if event['kind'] == 'local impact' and event['peer'] == group['owner']:
                local[key] += 1
            elif event['peer'] != group['owner']:
                if event['kind'] in ('matched impact', 'late impact', 'anchored impact'):
                    effects[key] += 1
                if event['kind'] == 'confirmed':
                    confirmations[key] += 1
    sent = Counter()
    points = {}
    received = {}
    contacts = {}
    quests = []
    for i, lines in r['evidence'].items():
        quests.append([int(m[1]) for line in lines if (m := re.match(r'\[gb-link\] quest=(\d+)', line))])
        for line in lines:
            early = re.match(r'\[gb-link\] queued slot=(\d+) shot=(\d+) count=\d+ kind=2 at=(\d+)', line)
            if early:
                contacts.setdefault((int(early[1]), int(early[2])), int(early[3]))
            point = re.match(r'\[gb-link\] point slot=(\d+) shot=(\d+) area=(\d+)', line)
            if point:
                points[int(point[1]), int(point[2])] = int(point[3])
            confirm = re.match(r'\[gb-link\] confirmed slot=(\d+) shot=(\d+) target=\d+ at=(\d+)', line)
            if confirm:
                received[int(confirm[1]), int(confirm[2])] = (i, int(confirm[3])/1000)
            m = re.match(r'\[gb-link\] sent slot=(\d+) shot=(\d+)', line)
            if m:
                sent[int(m[1]), int(m[2])] += 1
    observed = Counter((s['slot'], s['shot']) for s in stage['shots'] if s['match'])
    # Only exclude effects when we can establish the observer was elsewhere.
    # Both GetTickCount64 and the Windows recorder use the boot time origin.
    elsewhere = Counter()
    for key in local:
        shot = key[:2]
        if shot in received and shot in points:
            peer, when = received[shot]
            sample, area = min(locations[peer-1], key=lambda row: abs(row[0]-when))
            if abs(sample-when) <= .25 and area != points[shot]:
                elsewhere[key] += local[key]
            for impact in r['impacts']:
                if (impact['slot'], impact['shot']) == shot:
                    impact.update(hit_area=points[shot], observer_area=area,
                                  sample_delta_ms=round((sample-when)*1000))
                    if shot in contacts:
                        impact['queued_contact_ms'] = round(when*1000)-contacts[shot]
    damage = r['host_damage']
    return dict(quests=quests, seconds=round(stage['end']-stage['start'], 2),
                hp=[[h[0], h[-1], min(h)] for h in hp if h], clients=stage['clients'],
                health=health_summary(samples), native_launches=native,
                drops=Counter(s[4] for s in drops), bursts=len(bursts),
                multiple_drop_bursts=sum(v>1 for v in bursts.values()),
                settings=[s for s in r['relay'] if ' burst_ms ' in s or ' delay ' in s],
                network=r['network'], releases=sent.total(), matched=stage['matched'],
                all_releases_matched=bool(sent) and sent == observed and stage['total']==sent.total(),
                impacts=local.total(), confirmations=confirmations.total(), effects=effects.total(),
                observer_elsewhere=elsewhere.total(),
                missing_effects=list((local-elsewhere-effects).elements()),
                unexpected_effects=list((effects-(local-elsewhere)).elements()),
                all_impacts_matched=bool(local) and local == confirmations and local-elsewhere == effects,
                duplicate_events=r['duplicate_events'], unmatched_native=r['unmatched_native'],
                guest_reports=damage['applied'], ignored_copies=len(damage['ignored_copies']),
                repeated_reports=damage['repeated_reports'], shots=stage['shots'],
                impact_events=r['impacts'], bindings=r['bindings'], queue=r['queue'])


def evaluate(root, count=2):
    trials = []
    markers = []
    for i in range(1, count+1):
        start, end = [json.loads((root/f'{tag}{i}.json').read_text()) for tag in ('begin','end')]
        markers.extend([start, end])
        with TemporaryDirectory() as folder:
            result = score(root, start, end, Path(folder))
        result['saves_changed'] = [a['save'] != b['save'] for a,b in zip(start['peers'],end['peers'])]
        trials.append(result)
    bindings = [set((b['slot'], b['shot'], b['plant']) for b in t['bindings']) for t in trials]
    return dict(same_processes=all(len({m['peers'][i]['pid'] for m in markers}) == 1
                                   for i in (0,1)),
                reused_plant_keys=[sorted(a & b) for a, b in zip(bindings, bindings[1:])],
                hunts=trials)


if __name__ == '__main__':
    root = Path(sys.argv[1])
    if len(sys.argv) == 3:
        mark(root, sys.argv[2])
    else:
        print(json.dumps(evaluate(root), indent=2))
