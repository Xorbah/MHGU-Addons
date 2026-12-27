"""Audit natural flight retries and same-HP ground replays in one local hunt."""
from bisect import bisect_left, bisect_right
import json
import math
from pathlib import Path

from glide_draws import metric, nearest, read_draws


def _ms(delta):
    return round(1000*delta,3)


def _point(w,key):
    i=w.index(key)+1
    return [float(x) for x in w[i:i+3]]


def _num(w,key,kind=int):
    return kind(w[w.index(key)+1])


def _same(h,g):
    return bool(h and g and g.fresh and g.serial==h.serial and g.epoch==h.epoch and
                g.published==h.published and g.hp==h.hp and g.now>=h.published)


def _evidence(h,g,host,times):
    if not g:
        return None
    near=host[nearest(times,g.now)] if host else None
    paired=near and abs(near.now-g.now)<=.010001 and near.epoch==g.epoch
    return dict(frame=g.frame,qpc=g.now,serial=g.serial,published=g.published,
        hp=g.hp,epoch=g.epoch,native=list(g.actor),fresh=g.fresh,
        same_publication=_same(h,g),
        gap_to_target=round(math.dist(g.actor,h.actor),3) if h else None,
        y_to_target=round(abs(g.actor[1]-h.actor[1]),3) if h else None,
        host_within_10ms=near.serial if paired else None,
        time_skew_ms=_ms(g.now-near.now) if paired else None,
        timed_gap=round(math.dist(g.actor,near.actor),3) if paired else None,
        timed_dy=round(abs(g.actor[1]-near.actor[1]),3) if paired else None)


def _records(path):
    # An actual draw terminates the window. Do not search past another
    # callback, retry or draw for evidence of a successful retry.
    tags={'[glide]','[glide-flight]','[glide-hold]','[migration]','[flight-retry]',
          '[touch-check]','[echo-live]','[echo-start]','[ground-echo]'}
    rows=[]
    with path.open(errors='replace') as stream:
        for line in stream:
            w=line.split()
            if len(w)>=3 and w[1] in tags:
                rows.append(w)
    return rows


def _air_commit(w,h):
    return bool(h and w and w[1:3]==['[migration]','air'] and int(w[3])==h.serial and
                _num(w,'action')==0x6402 and _num(w,'hp')==_num(w,'owner')==h.hp and
                math.dist(_point(w,'at'),h.actor)<.10)


def _flight(rows,index,draws,evidence):
    calls=[];attempts=[];duplicates=[];holds=[];active=None;tried=set()
    active_draws=[];last_draw=None;older=[];prior_call=None;prior_air_commit=None
    pub=sorted((h.published,h.serial) for h in index.values())
    pub_times=[p[0] for p in pub]
    for i,w in enumerate(rows):
        if w[1]=='[glide]':
            g=draws[int(w[2])]
            if active and _same(index.get(active),g):
                active_draws.append(evidence(index[active],g))
                if last_draw and g.serial==last_draw.serial:
                    at=bisect_right(pub_times,g.now)-1
                    newer=at>=0 and pub[at][1]>g.serial
                    latest=index[pub[at][1]] if newer else None
                    older.append(dict(serial=g.serial,frame=g.frame,age_ms=_ms(g.now-g.published),
                        next_owner_sample=latest.serial if latest else None,
                        gap_to_newer_sample=round(math.dist(g.actor,latest.actor),3) if newer else None))
            last_draw=g
            continue
        if w[1]=='[touch-check]' or (w[1]=='[migration]' and w[2]!='air'):
            active=prior_air_commit=None
            continue
        if w[1]=='[migration]' and w[2]=='air':
            prior_air_commit=int(w[3]) if _air_commit(w,index.get(int(w[3]))) else None
            continue
        if w[1]=='[glide-flight]':
            n=int(w[2]);age=_num(w,'age',float)
            c=dict(serial=n,age_ms=_ms(age),seen=bool(_num(w,'seen')),match=bool(_num(w,'match')),
                repeated_hold=bool(_num(w,'repeat')),move=_num(w,'move'))
            if active==n and prior_call and prior_call['serial']==n:
                # A retry may already have consumed time before this age was logged.
                c.update(retry_observed=n in tried,inside_age_band=.029<=age<=.041,
                    eligibility='observed_attempt' if n in tried else
                    'age_only' if .029<=age<=.041 else 'outside_age_band')
                duplicates.append(c)
            if c['move']==1 and not c['repeated_hold']:
                active=n
            elif c['move'] in (2,3):
                active=None
            calls.append(c);prior_call=c
            continue
        if w[1]=='[glide-hold]':
            holds.append(dict(serial=int(w[2]),age_ms=_ms(float(w[4])),gap=float(w[6])))
            continue
        if w[1]!='[flight-retry]':
            continue
        n=int(w[2]);wait=_num(w,'wait',float);changed=bool(_num(w,'changed'))
        assert n not in tried and wait>=0,(n,wait)
        tried.add(n)
        first=None;commit=None;hold=None;draw=None;interrupted=False
        for j in range(i+1,len(rows)):
            u=rows[j]
            if u[1]=='[glide]':
                draw=draws[int(u[2])]
                break
            if u[1]=='[flight-retry]' or (u[1]=='[glide-flight]' and first is not None):
                interrupted=True
                break
            if u[1]=='[glide-flight]':
                first=u
            if u[1]=='[migration]' and u[2]=='air':
                commit=u
            if u[1]=='[glide-hold]':
                hold=u
        k=int(first[2]) if first else None
        old=index.get(n);new=index.get(k)
        identified=bool(old and new and old.epoch==new.epoch and old.hp==new.hp)
        advanced=bool(identified and k>n and new.published>old.published)
        accepted=bool(advanced and _num(first,'move')==1 and not _num(first,'repeat') and
                      _air_commit(commit,new))
        when=new.published+float(first[4]) if new and first else None
        age=_ms(when-wait-old.published) if old and when else None
        # changed=1 is merely a version transition. Explicitly require a
        # subsequent air write and an independent first matching native draw.
        visible=bool(accepted and not interrupted and _same(new,draw) and
                     draw.now>=when-.000051 and math.dist(draw.actor,new.actor)<.03)
        fallback=bool(hold and first and n==k==int(hold[2]) and _num(first,'repeat') and
                      _num(first,'move')==1)
        attempts.append(dict(serial=n,wait_ms=_ms(wait),changed=changed,
            prior_air_serial=active,prior_air_verified=bool(active==prior_air_commit==n and old and
                prior_call and prior_call['serial']==n and prior_call['move']==1),
            estimated_trigger_age_ms=age,age_consistent=None if age is None else 28.94<=age<=41.06,
            next_serial=k,newer_publication=advanced,new_air_before_draw=accepted,
            verified_new_draw=visible,fallback_hold=fallback,
            fallback_gap=float(hold[6]) if fallback else None,
            initial_gap=_num(commit,'gap',float) if accepted else None,
            before=evidence(old,last_draw),after=evidence(new or old,draw),
            interrupted=interrupted,outcome='new_air_draw' if visible else
            'new_air_unverified' if accepted else 'same_publication_hold' if fallback else
            'new_sample_no_air' if advanced else 'no_new_air_evidence'))
    return (dict(attempts=len(attempts),advanced=sum(r['changed'] for r in attempts),
        newer_publications=sum(r['newer_publication'] for r in attempts),
        new_air_before_draw=sum(r['new_air_before_draw'] for r in attempts),
        verified_new_draws=sum(r['verified_new_draw'] for r in attempts),
        unchanged_holds=sum(r['fallback_hold'] and not r['changed'] for r in attempts),
        unmatched=[r['serial'] for r in attempts if not r['verified_new_draw'] and not r['fallback_hold']],
        events=attempts,repeat_callbacks=duplicates,
        age_only_candidates=[c['serial'] for c in duplicates if c['eligibility']=='age_only']),
        dict(callbacks=len(calls),air_updates=sum(c['move']==1 and not c['repeated_hold'] for c in calls),
            holds=holds,repeat_draws=older,
            repeated_with_newer_sample=sum(r['next_owner_sample'] is not None for r in older),
            same_publication_xyz=metric([r['gap_to_target'] for r in active_draws]),
            same_publication_y=metric([r['y_to_target'] for r in active_draws]),
            timed_xyz=metric([r['timed_gap'] for r in active_draws if r['timed_gap'] is not None])))


def _ground(rows,index,guest,evidence):
    checks=[];starts={};events=[];live={};approved={};commits=set()
    clocks=[r.now for r in guest]
    for i,w in enumerate(rows):
        if w[1] not in ('[echo-live]','[echo-start]','[ground-echo]'):
            continue
        n=int(w[2]);h=index.get(n)
        if w[1]=='[echo-live]':
            native,target=_point(w,'native'),_point(w,'target')
            gate=dict(serial=n,epoch=_num(w,'epoch'),published=_num(w,'tx',float),
                now=_num(w,'now',float),hp=_num(w,'hp'),owner_hp=_num(w,'owner_hp'),
                action=_num(w,'action'),matched=bool(_num(w,'matched')),direct=bool(_num(w,'direct')),
                owner=bool(_num(w,'owner')),marker_age_ms=_ms(_num(w,'marker_age',float)),
                near=_num(w,'near'),anchor=_num(w,'anchor'),native=native,target=target,
                gap=round(math.dist(native,target),3),armed=bool(_num(w,'armed')),
                approved=bool(_num(w,'approved')))
            gate['verified_owner_pose']=bool(h and h.epoch==gate['epoch'] and
                h.published==gate['published'] and h.hp==gate['owner_hp'] and math.dist(target,h.actor)<.03)
            gate['age_ms']=_ms(gate['now']-gate['published'])
            # A duplicate publication leaves the earlier armed flag intact.
            # It need not supply the proof required for a new decision.
            if (gate['armed'] and n not in starts) or gate['approved']:
                assert gate['verified_owner_pose'] and gate['direct'] and gate['owner']
                assert gate['hp']==gate['owner_hp'] and -.002<=gate['age_ms']<=50.002
                assert 1399.97<=gate['gap']<=2900.03 and gate['action'] in (22023,7687,23303)
            if gate['approved']:
                assert n not in approved
                approved[n]=gate
            if gate['armed']:
                starts.setdefault(n,gate)
            live.setdefault(n,gate)
            checks.append(gate)
        elif w[1]=='[echo-start]':
            starts.setdefault(n,dict(serial=n,gap=float(w[4]),hp=int(w[6]),age_ms=_ms(float(w[8]))))
        else:
            assert n not in commits
            commits.add(n)
            hp=_num(w,'hp');gap=_num(w,'gap',float);target=_point(w,'at')
            age=_num(w,'age',float)
            begin=starts.get(n-1);end=approved.get(n)
            same=bool(h and h.hp==hp and math.dist(h.actor,target)<.03)
            when=h.published+age if h else None
            if end:
                assert abs(end['gap']-gap)<.05 and end['hp']==hp and abs(end['now']-when)<.00001
            first=next((int(rows[j][2]) for j in range(i+1,len(rows)) if rows[j][1]=='[glide]'),None)
            j=bisect_left(clocks,when-.000006) if when is not None else len(guest)
            g=guest[j] if j<len(guest) and guest[j].frame==first else None
            after=evidence(h,g)
            confirmed=bool(same and _same(h,g) and after['gap_to_target']<.03)
            elapsed=_ms(end['now']-begin['now']) if end and begin and 'now' in begin else None
            if elapsed is not None:
                assert 14.998<=elapsed<=80.002 and begin['epoch']==end['epoch']
                assert begin['action']==end['action'] and begin['hp']==end['hp']
            events.append(dict(serial=n,hp=hp,initial_gap=gap,age_ms=_ms(age),target=target,
                verified_owner_pose=same,paired_arm=bool(begin),confirmation_ms=elapsed,
                corroborated_decision=bool(begin and end),verified_first_draw=confirmed,
                first_draw=after,subsequent_draws=[evidence(index.get(d.serial),d)
                    for d in guest[j+1:j+4]] if g else []))
    return dict(armed_serials=sorted(starts),live_checks=len(checks),commits=len(events),
        verified_commits=sum(e['verified_first_draw'] for e in events),events=events,
        opportunities=list(starts.values()),unconfirmed_arms=[n for n in starts if n+1 not in commits],
        approvals_without_commit=sorted(approved.keys()-commits),
        rejected_candidates=[r for n,r in live.items() if not r['armed'] and not r['approved']],
        diagnostic_checks_available=bool(checks))


def analyze(folder):
    """Read an archived pair and return only observed, JSON-compatible evidence."""
    folder=Path(folder)
    host,guest=[read_draws(folder/(name+'.txt')) for name in ('HunterA','HunterB')]
    index={r.serial:r for r in host if r.serial}
    assert len({r.epoch for r in index.values()})<=1, 'Use one quest epoch per archive'
    assert len(index)==sum(bool(r.serial) for r in host), 'Ambiguous owner serials'
    times=[r.now for r in host]
    def evidence(h,g):
        return _evidence(h,g,host,times)
    rows=_records(folder/'HunterB.txt')
    retry,flight=_flight(rows,index,{d.frame:d for d in guest},evidence)
    return dict(scope='Natural callbacks only. A logged attempt proves the retry predicate ran. '
        'Callback age minus wait estimates trigger age and can include reread overhead. Duplicate '
        'callback age alone cannot prove eligibility. A newer owner sampling timestamp does not '
        'prove page visibility. Draw errors compare native actors, never chart or marker coordinates. '
        'Timed pairs use the nearest owner draw within 10 ms. Ground opportunities are unique '
        'observed first confirmations. Missing diagnostics cannot establish absence of rejected inputs.',
        retry=retry,flight=flight,ground=_ground(rows,index,guest,evidence))


if __name__=='__main__':
    import sys
    print(json.dumps(analyze(Path(sys.argv[1])),indent=2,allow_nan=False))
