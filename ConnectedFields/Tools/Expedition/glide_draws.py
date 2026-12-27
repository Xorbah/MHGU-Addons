"""Compare independently read monster positions when each chart is drawn.

The party packet and the chart output are separate from the native actor.
All percentages refer to HUD draws, never to a claim about the mesh or bones.
"""
from bisect import bisect_left
import math
from typing import NamedTuple
from drift_metrics import _ms, _delta


class Draw(NamedTuple):
    stamp: str
    frame: int
    now: float
    epoch: int
    serial: int
    published: float
    hp: int
    seq: int
    fresh: bool
    actor: tuple
    packet: tuple
    chart: tuple


def read_draws(path):
    rows=[]
    for line in path.read_text(errors='replace').splitlines():
        if '[glide] ' not in line:continue
        ts, _, frame, now, epoch, serial, published, hp, seq, use, *positions=line.split()
        assert len(positions)==9 and use in ('0','1')
        actor,packet,chart=[tuple(map(float,positions[i:i+3])) for i in (0,3,6)]
        d=Draw(ts,int(frame),float(now),int(epoch),int(serial),float(published),
               int(hp),int(seq),use=='1',actor,packet,chart)
        assert all(map(math.isfinite,actor+packet+chart))
        if d.fresh:
            assert d.seq and d.epoch and d.serial and d.hp and -.000002<=d.now-d.published<=.090002
            assert math.dist(actor,chart)<350.03
        elif d.seq and chart[0]>-100000:
            assert chart==packet
        elif not d.seq:assert chart==actor
        if rows:assert d.now>=rows[-1].now and d.frame>rows[-1].frame
        rows.append(d)
    return rows


def nearest(times,t):
    i=bisect_left(times,t)
    return min(range(max(0,i-1),min(i+1,len(times))),key=lambda j:abs(times[j]-t))


def pair_draws(host,guest):
    ht=[d.now for d in host]
    gt=[d.now for d in guest]
    for i,h in enumerate(host):
        j=nearest(gt,h.now)
        g=guest[j]
        if abs(g.now-h.now)<=.010001 and nearest(ht,g.now)==i:
            yield h,g


def chart_point(v):
    # Reproduce chart.frag location(), then the vertex shader and 720p rect.
    def smooth(a,b,x):
        t=max(0,min(1,(x-a)/(b-a)))
        return t*t*(3-2*t)
    x,_,z=v
    mix=smooth(5300,8200,z)*(1-smooth(0,1500,x))
    return (164/147*((x-35500)*.00303*(1-mix)-125*mix),
            151/108*((z-3500)*.00286*(1-mix)+42*mix))


def metric(values):
    vals=sorted(values)
    if not vals:return dict(count=0)
    return dict(count=len(vals),median=round(vals[(len(vals)-1)//2],4),
                mean=round(sum(vals)/len(vals),4),
                p95=round(vals[math.ceil(.95*len(vals))-1],4),
                p99=round(vals[math.ceil(.99*len(vals))-1],4),peak=round(vals[-1],4))


def section(draws,pairs):
    visible=[g for g in draws if g.seq and g.chart[0]>-100000]
    def compared(rows,target):
        def gap(g,ref):
            return math.dist(chart_point(getattr(g,target)),chart_point(ref))
        a=[gap(g,g.actor) for g in rows]
        b=[gap(g,h.actor) for h,g in pairs if g.seq and g.chart[0]>-100000]
        return dict(to_guest_actor=metric(a),to_host_actor=metric(b),
                    over_one_pixel_guest=sum(x>1 for x in a),over_one_pixel_host=sum(x>1 for x in b))
    v=[abs(h.actor[1]-g.actor[1]) for h,g in pairs]
    largest=sorted(zip(v,pairs),key=lambda item:-item[0])[:6]
    return dict(guest_draws=len(draws),fresh_draws=sum(g.fresh for g in visible),
                unavailable=len(draws)-len(visible),packet=compared(visible,'packet'),
                displayed=compared(visible,'chart'),paired_actor_y=metric(v),
                over_100=sum(x>100 for x in v),
                worst=[dict(y_gap=round(e,2),host=h.stamp,guest=g.stamp,
                            skew_ms=round((g.now-h.now)*1000,2),
                            serials=[h.serial,g.serial],positions=[h.actor,g.actor])
                       for e,(h,g) in largest])


def publication_alignment(host,guest,flight):
    """Diagnose a systematic one-step delay without hiding time-matched gaps."""
    by_key={(h.epoch,h.serial,h.published):h for h in host if h.serial}
    details=[]
    for window in flight['windows']:
        left,right=(_ms('['+window[k]+']') for k in ('start','end'))
        def inside(g):
            t=_ms(g.stamp)
            return _delta(t,left)>=0 and _delta(right,t)>=0
        matches=[]
        for g in guest:
            if not inside(g):continue
            h=by_key.get((g.epoch,g.serial,g.published))
            if not h or not inside(h):continue
            matches.append(dict(serial=g.serial,owner=h.stamp,guest=g.stamp,
                       sample_age_ms=round((g.now-g.published)*1000,2),
                       age_ms=round((g.now-h.now)*1000,2),
                       actor_y=round(abs(g.actor[1]-h.actor[1]),2),
                       chart_to_owner_px=round(math.dist(chart_point(g.chart),chart_point(h.actor)),4),
                       fresh=g.fresh))
        trip=window['migration']
        # A publication logged on the guest side is the exact XYZ applied
        # for that serial. Compare to the independent host draw in the same
        # update and the preceding update. The guest can display it later.
        logged={d.serial:d for d in host if inside(d)}
        writes=[]
        for m in trip['events']:
            if m['kind']!='air':continue
            h=logged.get(m['serial'])
            prev=logged.get(m['serial']-1)
            if h and prev:
                writes.append(dict(serial=h.serial,time=h.stamp,
                    current=round(math.dist(h.actor,m['pos']),3),
                    previous=round(math.dist(prev.actor,m['pos']),3)))
        owner=window['actors']['owner_arrival']
        native=window['actors']['native_arrival']
        details.append(dict(route=window['route']['name'],start=window['start'],end=window['end'],
            landing_skew_ms=_delta(_ms(native['time']),_ms(owner['time'])) if native and owner else None,
            last_accepted_serial_y=metric([r['actor_y'] for r in matches]),
            same_update_actor_y=metric([r['actor_y'] for r in matches if r['fresh']]),
            applied_to_host_current=metric([r['current'] for r in writes]),
            applied_to_host_previous=metric([r['previous'] for r in writes]),
            paired_draws=matches,applied_air=writes))
    return details


def analyze(folder,flight,start_hp):
    host,guest=[read_draws(folder/(name+'.txt')) for name in ('HunterA','HunterB')]
    assert all(not d.fresh and d.actor==d.chart for d in host)
    start=next(d.now for d in host if 0<d.hp<start_hp)
    end=min(host[-1].now,guest[-1].now)
    host,guest=([d for d in rows if start<=d.now<=end] for rows in (host,guest))
    assert host and guest
    pairs=list(pair_draws(host,guest))
    assert pairs and len({h.frame for h,g in pairs})==len({g.frame for h,g in pairs})==len(pairs)
    windows=[(_ms('['+w['start']+']'),_ms('['+w['end']+']')) for w in flight['windows']]
    def travel(row):
        t=_ms(row.stamp)
        return any(_delta(t,a)>=0 and _delta(b,t)>=0 for a,b in windows)
    result=dict(scope='Raw host and guest actor reads at the chart draw, mutual nearest within 10 ms. '
                'Map errors project XZ at 1280x720. Packet is the original party position and displayed '
                'is the current map center, both from each same guest frame. Last accepted serial includes '
                'reused readings. Same update compares the fresh chart subset only. All time pairs are retained. '
                'No bone or pixel heights are inferred.',
                host_draws=len(host),guest_draws=len(guest),paired=len(pairs),
                all=section(guest,pairs),alignment=publication_alignment(host,guest,flight))
    for k,flag in [('flight',True),('other',False)]:
        result[k]=section([d for d in guest if travel(d)==flag],
                          [(h,g) for h,g in pairs if travel(h)==flag])
    return result
