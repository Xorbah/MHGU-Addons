"""Read-only audit of recorded launch, flight and landing draws on the shared PC."""
from bisect import bisect_left
from collections import Counter
import json
import math
from pathlib import Path

from glide_draws import read_draws, metric, nearest
import glide_flight as routes
from tandem_motion import _records, _flight, _same, _evidence, _air_commit


def _ms(t):
    return round(t*1000,3)


def _xyz(w,key):
    i=w.index(key)+1
    return tuple(map(float,w[i:i+3]))


def _report_draw(h,g):
    if not h or not g:
        return None
    return dict(frame=g.frame,serial=g.serial,actor=g.actor,hp=g.hp,
                after_host_ms=_ms(g.now-h.now),same_publication=_same(h,g),
                xyz=round(math.dist(h.actor,g.actor),3),
                y=round(abs(h.actor[1]-g.actor[1]),3))


def _guest_events(path):
    calls=[];lifts={};hops={};checks={};touches={};landed=[];retries=[];holds=[]
    pending=[]
    with path.open(errors='replace') as stream:
        for line in stream:
            if not any(t in line for t in ('[glide-flight]','[glide] ','[flight-lift]','[hop-check]',
                    '[touch-check]','[touch-ground]','[migration]','[flight-retry]','[glide-hold]')):
                continue
            w=line.split()
            if len(w)<3:continue
            t=w[1]
            if t=='[glide]':
                for item in pending:item['frame']=int(w[2])
                pending.clear()
            elif t=='[glide-flight]':
                # Multiple calls without an intervening draw must not all
                # get credit for the same subsequent visible position.
                pending.clear()
                c=dict(serial=int(w[2]),age=float(w[4]),path=int(w[6]),match=int(w[8]),
                       repeat=int(w[10]),move=int(w[12]),frame=None,commit=None)
                calls.append(c);pending.append(c)
            elif t=='[migration]':
                if w[2]=='landing':landed.append(w)
                if pending and pending[-1]['serial']==int(w[3]):pending[-1]['commit']=w
            elif t=='[flight-lift]' and int(w[4]) and int(w[6]):
                lifts[int(w[2])]=w
            elif t=='[hop-check]' and int(w[4])==routes.TRAVEL:
                hops[int(w[2])]=w
            elif t=='[touch-check]':checks[int(w[2])]=w
            elif t=='[touch-ground]':touches[int(w[2])]=w
            elif t=='[flight-retry]':retries.append(w)
            elif t=='[glide-hold]':holds.append(w)
    return calls,lifts,hops,checks,touches,landed,retries,holds


def _windows(host,sources,lifts):
    # Observe high excursions independently of the guest. No guest write
    # or release-specific route name is needed to discover a new flight.
    start=None
    for i in range(len(host)+1):
        if i<len(host) and host[i].actor[1]>routes.HIGH:
            if start is None:start=i
            continue
        if start is None:continue
        first=host[start]
        candidates=[h for h in host[max(0,start-12):start+1] if h.epoch==first.epoch and
                    first.published-h.published<=.55 and (h.serial in lifts or
                    (h.serial in sources and h.actor[1]-sources[h.serial]['before']>=250.))]
        end=host[i] if i<len(host) else None
        # Elevated scenery alone is insufficient to infer a travel action.
        if candidates or any(h.serial in sources for h in host[start:i]):
            yield candidates[0] if candidates else None,first,end
        start=None


def _origin(index,calls,k,armed):
    # The last walking step can be outside the start gate. Walk only
    # through distinct, consecutive qualifying ground callbacks. Do not
    # infer a launch serial by subtracting an update count from a serial.
    if not k:return None
    after=index[k];seen=set()
    for c in reversed(calls):
        n=c['serial']
        if n>=k or n in seen:continue
        h=index.get(n)
        if (c['move'] or not h or h.epoch!=after.epoch or h.hp!=after.hp or
                not 0<after.published-h.published<=.25 or index[k].published-h.published>3.):
            break
        seen.add(n)
        after=h
        if len(seen)==armed:break
    return after if seen and (not armed or len(seen)==armed) else None


def _route(ground,arrival):
    x=ground.actor if ground else None
    y=arrival.actor if arrival else None
    origin=next((name for name,gate in [('area5',routes._launch),('north',routes._north_start),
        ('boundary',routes._boundary_start),('parallel',routes._parallel_start),
        ('valley',routes._launch_two),('area4',routes._launch_four)] if x and gate(x)),'unknown')
    ends={'area5':('5->2',routes._arrival),'north':('2->1',routes._north_end),
          'boundary':('2->1',routes._boundary_end),'parallel':('2->1',routes._parallel_end),
          'valley':('2->1',routes._arrival_one),'area4':('4->2',routes._west_two)}
    match=ends.get(origin)
    return dict(name=match[0] if match and y and match[1](y) else 'unknown',
                origin=origin,start=x,end=y)


def _air(calls,host,index,frames,issues):
    ht=[h.now for h in host]
    offsets=Counter();timed=[];fallback=[];same=[];missing=[];writes=0
    for c in calls:
        if c['move']!=1:continue
        k=c['serial'];h=index.get(k);g=frames.get(c['frame'])
        if _air_commit(c['commit'],h):writes+=1
        if not h or not g or not _same(h,g):
            missing.append(dict(serial=k,draw=g.frame if g else None,draw_serial=g.serial if g else None))
            continue
        d=math.dist(h.actor,g.actor)
        same.append(d)
        if d>.03:issues.append(dict(kind='air_draw_error',serial=k,frame=g.frame,error=round(d,3)))
        u=host[nearest(ht,g.now)]
        dt=u.now-g.now
        pair=abs(dt)<=.010001 and u.epoch==g.epoch and u.hp==g.hp
        if pair:
            offsets[str(u.serial-k)]+=1
            timed.append(math.dist(u.actor,g.actor))
        if not (c['repeat'] or (pair and u.serial!=k) or d>.03):continue
        n=index.get(k+1)
        when=h.published+c['age']
        delta=n.published-when if n else None
        fallback.append(dict(serial=k,frame=g.frame,repeat=bool(c['repeat']),age_ms=_ms(c['age']),
            same_publication_xyz=round(d,3),timed_serial=u.serial if pair else None,
            timed_xyz=round(math.dist(u.actor,g.actor),3) if pair else None,
            host_draw_delta_ms=_ms(dt) if pair else None,
            next_sample_after_callback_ms=_ms(delta) if n else None,
            next_sample_after_guest_draw_ms=_ms(n.published-g.now) if n else None,
            next_sample_xyz=round(math.dist(n.actor,g.actor),3) if n else None,
            outside_retry_budget=delta>.00155 if n else None))
    return dict(verified_air_commits=writes,first_draw_same_publication_xyz=metric(same),
                first_draw_timed_xyz=metric(timed),timed_serial_offsets=dict(offsets),
                unpaired_calls=missing),fallback


def analyze(folder):
    """Return observations, including absent evidence and unknown routes, without a pass quota."""
    folder=Path(folder)
    paths=[folder/(n+'.txt') for n in ('HunterA','HunterB')]
    report=dict(scope='Native actor draws. Same-publication pairs require equal epoch, serial, clock, '
        'HP and a fresh chart reference. Timed pairs use the nearest host draw within 10 ms. '
        'Positive timing offsets mean a later host event. Host sampling time is not page availability. '
        'Logged callback ages are rounded. Ground arrival is distinct from landing confirmation. '
        'Route labels use observed gates. Unknown or incomplete evidence is reported without inferring success.',
        coverage={},departures=[],landings=[],flight={},retry={},fallback=[],issues=[])
    issues=report['issues']
    for p in paths:
        if not p.is_file():issues.append(dict(kind='missing_log',name=p.name))
    if issues:return report
    host,guest=[read_draws(p) for p in paths]
    index={h.serial:h for h in host if h.serial}
    frames={g.frame:g for g in guest}
    ht=[h.now for h in host];gt=[g.now for g in guest]
    report['coverage']=dict(host_draws=len(host),guest_draws=len(guest),
        epochs=sorted({h.epoch for h in index.values()}))
    if not index or not guest:
        issues.append(dict(kind='missing_actor_draws'))
        return report
    if len(index)!=sum(bool(h.serial) for h in host) or len(report['coverage']['epochs'])>1:
        issues.append(dict(kind='ambiguous_session'))
        return report
    from verify_arrivals import _sources
    sources=_sources(folder)
    calls,lifts,hops,checks,touches,landed,retries,holds=_guest_events(paths[1])
    retry,flight=_flight(_records(paths[1]),index,frames,lambda h,g:_evidence(h,g,host,ht))
    details,fallback=_air(calls,host,index,frames,issues)
    flight.update(details)
    report.update(flight=flight,retry=retry,fallback=fallback)
    report['coverage'].update(travel_sources=len(sources),lift_checks=len(lifts),
        landing_writes=len(landed),retry_attempts=len(retries),holds=len(holds))
    windows=list(_windows(host,sources,lifts))
    report['coverage']['excursions']=len(windows)
    for i,(edge,high,low) in enumerate(windows):
        limit=windows[i+1][1].serial if i+1<len(windows) else max(index)+1
        k=edge.serial if edge else None
        w=lifts.get(k);r=hops.get(k);src=sources.get(k)
        a=index.get(k-1) if k else None
        c=next((x for x in calls if x['serial']==k),None)
        g=frames.get(c['frame']) if c else None
        if not g and edge:g=next((u for u in guest if _same(edge,u)),None)
        draw=_report_draw(edge,g)
        first_air=next((x for x in calls if (k or high.serial)<=x['serial']<limit and
                        (not low or x['serial']<low.serial) and x['move']==1),None)
        start=_origin(index,calls,k,int(w[6]) if w else None)
        check=next((j for j in sorted(checks) if low and low.serial<=j<limit and
                    j in index and 0<=index[j].published-low.published<=1.),None)
        ground=index.get(check)
        if not ground and low:
            ground=next((index[j] for j in range(low.serial,min(low.serial+30,limit))
                         if j in index and index[j].actor[1]<=1100.),None)
        route=_route(start or a,ground)
        used=bool(int(w[12])) if w else None
        source_ok=bool(a and edge and src and abs(a.actor[1]-src['before'])<.03 and
                       math.dist(edge.actor,src['pos'])<.03 and edge.hp==src['hp']==a.hp)
        proof=bool(source_ok and w and r and c and a.serial==int(w[4]) and
            int(w[8])==int(w[10])==c['path']==1 and c['move']==0 and c['repeat']==0 and
            int(r[24])==int(r[26])==edge.hp and abs(float(w[20])-edge.actor[1])<.03 and
            abs(float(w[18])-float(r[16]))<.03 and 0<=c['age']<=.05005 and
            abs(float(r[8])-c['age'])<=.000051 and g and c['frame']==g.frame and
            g.now>=edge.published+c['age']-.000051)
        verified=bool(used and proof and draw and draw['same_publication'] and draw['y']<=.03 and
                      abs(float(w[18])-edge.actor[1])<.03)
        if used and not verified:issues.append(dict(kind='unverified_lift',serial=k))
        report['departures'].append(dict(route=route,serial=k,first_high=high.serial,
            previous=a.actor if a else None,owner=edge.actor if edge else None,
            rise=round(edge.actor[1]-a.actor[1],3) if edge and a else None,
            source_verified=source_ok,armed=int(w[6]) if w else None,used=used,
            first_approach=start.serial if start else None,
            path=bool(int(w[8])) if w else None,owner_agrees=bool(int(w[10])) if w else None,
            callback_age_ms=_ms(c['age']) if c else None,native_y=float(w[14]) if w else None,
            regular_y=float(w[16]) if w else None,final_y=float(w[18]) if w else None,
            draw=draw,verified_lift=verified,first_air=first_air['serial'] if first_air else None,
            air_on_next=bool(k and first_air and first_air['serial']==k+1)))
        result=dict(route=route,first_high=high.serial,first_low=low.serial if low else None,
            ground=ground.serial if ground else None,status='missing_ground',verified=False)
        report['landings'].append(result)
        if not ground:continue
        n=ground.serial
        touch=touches.get(n)
        arrival=next((u for u in guest[bisect_left(gt,ground.published):bisect_left(gt,ground.published+2.)]
            if u.epoch==ground.epoch and u.hp==ground.hp and abs(u.actor[1]-ground.actor[1])<=150
            and math.dist(u.actor[::2],ground.actor[::2])<=850),None)
        m=next((u for u in landed if n<=int(u[3])<min(limit,n+25)),None)
        end=int(m[3]) if m else None
        updates=[x for x in calls if end and n<=x['serial']<=end]
        unique=list(dict.fromkeys(x['serial'] for x in updates))
        duration=None
        if updates and unique[0]==n and unique[-1]==end and end in index:
            duration=_ms(index[end].published+updates[-1]['age']-ground.published-updates[0]['age'])
        committed=bool(m and end in index and int(m[5])==routes.TRAVEL and
            int(m[13])==int(m[15])==index[end].hp and math.dist(_xyz(m,'at'),index[end].actor)<.10)
        stable=bool(committed and duration is not None and duration>=64.899 and len(unique)>=3 and
                    updates[-1]['move']==2 and all(x['move']==0 for x in updates[:-1]))
        applied=frames.get(updates[-1]['frame']) if updates and updates[-1]['move']==2 else None
        after=_report_draw(index.get(end),applied)
        confirmed=bool(stable and after and after['same_publication'] and after['xyz']<=.03)
        result.update(status='verified' if confirmed else 'unverified_landing' if m else 'no_confirmation',
            verified=confirmed,confirmation=end,confirmed_pose=committed,stable=stable,
            confirmed_draw=after,distinct_updates=unique,confirmation_ms=duration,
            arrival=_report_draw(ground,arrival),touch_write=bool(touch),
            touch_target_verified=bool(touch and int(touch[4])==ground.hp and
                math.dist(_xyz(touch,'at'),ground.actor)<.03),
            extra_high_draws=sum(u.actor[1]>routes.HIGH for u in
                guest[bisect_left(gt,ground.now):bisect_left(gt,arrival.now)]) if arrival else None)
        if m and not confirmed:issues.append(dict(kind='unverified_landing',serial=end))
    observed={d['serial'] for d in report['departures']}
    report['coverage'].update(unpaired_lift_checks=sorted(set(lifts)-observed),
        unpaired_landing_writes=sorted({int(w[3]) for w in landed}-
                                    {d.get('confirmation') for d in report['landings']}))
    return report


if __name__=='__main__':
    import sys
    print(json.dumps(analyze(Path(sys.argv[1])),indent=2,allow_nan=False))
