"""Audit recorded Area 5 holds. Read files only, never contact a running client."""
import json
import math
from pathlib import Path

from drift_metrics import _delta, _ms
from glide_draws import pair_draws, read_draws


def _events(lines):
    """Keep order within a millisecond, including duplicate publication checks."""
    for index,line in enumerate(lines):
        if not any(t in line for t in ('[glide-ground]', '[replica-check]', '[replica]',
                                       '[test-delay]', '[migration]', '[rollback]', '[touch-ground]')):
            continue
        w = line.split()
        if len(w) < 3:
            continue
        tag = w[1]
        r = dict(index=index, time=w[0], at=_ms(line))
        if tag == '[glide-ground]':
            fields = dict(zip(w[3::2],w[4::2]))
            r.update(kind='hold', serial=int(w[2]), age=float(fields['age']),
                     gap=float(fields['gap']))
            for key,cast in [('prior',float),('hp',int),('owner',int),('match',int),('action',int)]:
                if key in fields:
                    r[key] = cast(fields[key])
        elif tag == '[test-delay]':
            r.update(kind='delay', serial=int(w[2]), recorded_serial=int(w[4]),
                     hp=int(w[6]), actual=list(map(float,w[8:11])),
                     input=list(map(float,w[12:15])), owner=list(map(float,w[16:19])),
                     gap=float(w[20]), clock=float(w[22]))
        elif tag == '[replica-check]':
            r.update(kind='check', serial=int(w[2]), age=float(w[4]), before=float(w[6]),
                     after=float(w[8]), agree=int(w[10]), valid=int(w[12]),
                     bridge=int(w[14]), hp=int(w[16]), owner=int(w[18]))
        elif tag == '[replica]' and w[2] == 'bridge':
            r.update(kind='bridge', serial=int(w[3]), before=float(w[5]),
                     after=float(w[7]), hp=int(w[9]))
        elif tag == '[replica]' and w[2] == 'reacquired':
            r.update(kind='reacquired', serial=int(w[3]), hp=int(w[5]), owner=int(w[7]))
        elif tag == '[replica]' and w[2] == 'released':
            r.update(kind='identity_released')
        elif tag == '[replica]' and w[2] == 'pause':
            r.update(kind='pause', serial=int(w[3]))
        elif tag in ('[migration]', '[rollback]', '[touch-ground]'):
            r.update(kind=tag[1:-1], serial=int(w[3] if tag=='[migration]' else w[2]))
        else:
            continue
        yield r


def _public(row, start):
    if row is None:
        return None
    return dict({k:v for k,v in row.items() if k not in ('index','at')},
                elapsed_ms=_delta(row['at'],start))


def _draws(host,guest):
    if not host or not guest:
        return []
    result = []
    for h,g in pair_draws(host,guest):
        # Never compare across quest identities or confuse a chart point
        # (possibly a packet or prior owner's position) with either actor.
        if not h.epoch or h.epoch != g.epoch or not h.hp or not g.hp:
            continue
        result.append(dict(at=_ms(g.stamp), time=g.stamp, host_time=h.stamp,
                           host_frame=h.frame, guest_frame=g.frame,
                           serial=h.serial, guest_serial=g.serial, epoch=h.epoch,
                           skew_ms=round((g.now-h.now)*1000,3),
                           hp=g.hp, owner=h.hp, gap=math.dist(h.actor,g.actor)))
    return result


def _triple(rows, key, adjacent_frames=False):
    streak = []
    for row in rows:
        if row[key] > 100:
            streak = []
            continue
        if streak:
            last = streak[-1]
            if (not 0 < _delta(row['at'],last['at']) <= 250
                    or row.get('epoch') != last.get('epoch')
                    or (adjacent_frames and row['guest_frame'] != last['guest_frame']+1)):
                streak = []
        streak.append(row)
        if len(streak) == 3:
            return streak
    return []


def _same(values):
    return len(set(values)) == 1 if values and None not in values else None


def _incident(group, events, pairs, delays, next_hold, last_stamp):
    first, last = group[0], group[-1]
    start = first['at']
    stop = next_hold['index'] if next_hold else events[-1]['index']+1
    def public(r):
        return _public(r,start)
    window = [r for r in events if first['index'] <= r['index'] < stop
              and 0 <= _delta(r['at'],start) <= 6000]
    held_serials = {r['serial'] for r in group}
    related = [r for r in delays if -500 <= _delta(r['at'],start) <= 550]
    injected = [r for r in related if any(r['serial']==q['serial'] and
                0 <= _delta(q['at'],r['at']) <= 90 for q in group)]
    source = 'injected' if injected else 'uncertain' if related else 'natural'
    checks = [r for r in window if r['kind']=='check']
    dedicated = [c for c in checks if c['serial'] in held_serials and
                 any(q['serial']==c['serial'] and q['index'] < c['index'] and
                     0 <= _delta(c['at'],q['at']) <= 90 and abs(c['age']-q['age']) < .0002
                     for q in group)]
    checked = {r['serial'] for r in dedicated}
    unchanged = all(not r['valid'] and not r['bridge'] and r['before']==r['after']
                    for r in dedicated)
    hold_hp = [q.get('hp') for q in group] + [r['hp'] for r in dedicated]
    owner_hp = [q.get('owner') for q in group] + [r['owner'] for r in dedicated]
    prior = [q.get('prior') for q in group]
    hold = dict(checks=len(group), publications=len(held_serials),
                duplicates=len(group)-len(held_serials), first=public(first), last=public(last),
                duration_ms=_delta(last['at'],start), peak_gap=max(q['gap'] for q in group),
                last_match_age_ms=round(1000*prior[-1],2) if prior[-1] is not None else None,
                within_deadline=all(0<=v<=.5501 for v in prior) if None not in prior else None,
                in_band=all(3599.95<=q['gap']<=4000 and 0<=q['age']<=.0901 for q in group),
                checked_publications=len(checked), missing_checks=sorted(held_serials-checked),
                no_follower_movement=unchanged if not unchanged or checked==held_serials else None,
                stable_hp=_same(hold_hp+owner_hp),
                corroborated=all(q.get('match')==1 for q in group)
                             if all('match' in q for q in group) else None,
                rows=[public(q) for q in group])
    after = [r for r in window if r['index']>last['index'] and r not in dedicated]
    interruptions = []
    for r in after:
        if r['kind'] in ('identity_released','pause','migration','rollback','touch-ground'):
            interruptions.append(r)
        elif r['kind']=='check' and r['before']>=3600 and not r['valid']:
            # follow_sample clears the match on an out-of-range input
            # that was not held. Expiry is just one possible reason.
            reason = 'outside_range_unheld'
            if prior[-1] is not None and prior[-1]+_delta(r['at'],last['at'])/1000 > .552:
                reason = 'outside_range_after_deadline'
            interruptions.append(dict(r,kind=reason))
    limit = interruptions[0]['index'] if interruptions else stop
    clean = [r for r in after if r['index']<limit]
    attempts = [r for r in clean if r['kind']=='check' and 0<=r['age']<=.1801
                and r['agree'] and 1400<=r['before']<3600 and r['bridge']>0]
    in_range = next(iter(attempts),None)
    bridges = [r for r in clean if r['kind']=='bridge']
    step = next(iter(bridges),None)
    reacquired = next((r for r in clean if r['kind']=='reacquired'),None)
    bridge_checks = [r for r in attempts if step and r['index']<step['index']]
    checked_step = next((r for r in reversed(bridge_checks)
                         if r['serial']==step['serial'] and r['valid']),None)
    # A failed bridge may restart its count at one. Only the final run of
    # distinct observations can establish the eligibility of this step.
    reset = max((i for i,r in enumerate(bridge_checks) if r['bridge']==1),default=0)
    credit = bridge_checks[reset:]
    evidence = None
    if checked_step and credit and credit[0]['bridge']==1:
        evidence = dict(readings=len(credit), elapsed_ms=_delta(step['at'],credit[0]['at']),
                        distinct=len({r['serial'] for r in credit}),
                        counts=[r['bridge'] for r in credit])
        evidence['continuous'] = (evidence['counts']==list(range(1,len(credit)+1))
                                  and evidence['distinct']==len(credit))
    end = 6000
    if interruptions:
        end = min(end,_delta(interruptions[0]['at'],start)-1)
    if next_hold:
        end = min(end,_delta(next_hold['at'],start)-1)
    # A draw before the delayed guest actually appears is not recovery.
    # Begin the search after the final hold and the last injected pose.
    gate = max([_delta(last['at'],start)] + [_delta(r['at'],start) for r in related])
    observed = [r for r in pairs if 0<=_delta(r['at'],start)<=end]
    # A transient near sample before recovery must not start a streak.
    far = next((r for r in observed if r['gap']>=1400),None)
    if far:
        gate = max(gate,_delta(far['at'],start))
    if step:
        gate = max(gate,_delta(step['at'],start))
    direct = [r for r in observed if gate<_delta(r['at'],start)]
    close = next((r for r in direct if r['gap']<=100),None)
    triple = _triple(direct,'gap')
    frames = _triple(direct,'gap',True)
    near_checks = [r for r in clean if r['kind']=='check' and r['valid']]
    check_close = next((r for r in near_checks if r['after']<=100),None)
    observed_far = far is not None
    outcome = 'incomplete'
    if (reacquired and step and step['index']<reacquired['index'] and evidence
            and evidence['continuous'] and evidence['readings']>=5 and evidence['elapsed_ms']>=140
            and triple and observed_far and hold['no_follower_movement'] is True
            and hold['stable_hp'] is True and hold['within_deadline'] is True
            and hold['corroborated'] is True and hold['in_band']):
        outcome = 'observed_recovery'
    elif interruptions:
        outcome = 'interrupted'
    elif reacquired:
        outcome = 'reacquired_unconfirmed'
    elif step:
        outcome = 'bridge_only'
    return dict(source=source, outcome=outcome, hold=hold,
                tested_inputs=[public(r) for r in related], linked_delay_count=len(injected),
                first_in_range=public(in_range), first_bridge=public(step),
                first_bridge_check=public(checked_step),
                first_bridge_evidence=evidence,
                bridge_started_ms=(_delta(step['at'],in_range['at']) if in_range and step else None),
                bridge_steps=len(bridges), bridge_rows=[public(r) for r in bridges],
                reacquired=public(reacquired), first_check_within_100=public(check_close),
                paired_readings=len(observed), paired_gap_over_1400=observed_far,
                paired_peak=max((r['gap'] for r in observed),default=None),
                within_100=public(close), three_within_100=[public(r) for r in triple],
                adjacent_guest_frames=[public(r) for r in frames],
                interruptions=[public(r) for r in interruptions],
                observed_ms=max(0,min(end,_delta(last_stamp,start))))


def analyze(folder):
    """Report recorded ground holds and the evidence for each recovery."""
    folder = Path(folder)
    host, guest = folder/'HunterA.txt',folder/'HunterB.txt'
    events = list(_events(guest.read_text(encoding='utf-8-sig',errors='replace').splitlines()))
    delays = [r for r in events if r['kind']=='delay']
    groups = []
    broken = False
    for r in events:
        if r['kind']=='hold':
            if (not groups or broken or not 0<=_delta(r['at'],groups[-1][0]['at'])<=551
                    or r['serial']<groups[-1][-1]['serial']):
                groups.append([])
            groups[-1].append(r)
            broken = False
        elif (r['kind'] in ('identity_released','pause','migration','rollback','touch-ground',
                            'bridge','reacquired') or (r['kind']=='check' and r['before']<3600)):
            broken = True
    incidents = []
    if groups:
        a,b = read_draws(host),read_draws(guest)
        pairs = _draws(a,b)
        last_stamp = events[-1]['at']
        if b and _delta(_ms(b[-1].stamp),last_stamp)>0:
            last_stamp = _ms(b[-1].stamp)
        for i,group in enumerate(groups):
            following = groups[i+1][0] if i+1<len(groups) else None
            incidents.append(_incident(group,events,pairs,delays,following,last_stamp))
    sources = {e['source'] for e in incidents}
    coverage = 'none' if not sources else next(iter(sources)) if len(sources)==1 else 'mixed'
    return dict(scope='Observed guest hold decisions and distinct collision checks. Unchanged gap '
                'and HP refer to logged follower inputs and decisions, not a memory write trace. '
                'Injected inputs are reported separately. Independent distances use same-epoch '
                'native monster XYZ at mutually nearest HUD draws within 10 ms. Three successive '
                'paired readings may skip frames, with no interval above 250 ms. Follow-up stops '
                'at another hold, loss or competing correction, or six seconds after the first hold.',
                coverage=coverage, held_checks=sum(map(len,groups)), test_delay_count=len(delays),
                incidents=incidents, incident_count=len(incidents),
                observed_recoveries=sum(e['outcome']=='observed_recovery' for e in incidents))


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path)
    print(json.dumps(analyze(parser.parse_args().folder),indent=2,allow_nan=False))
