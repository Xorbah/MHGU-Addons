"""Inspect native monster motion around landing in an archived local hunt."""
import argparse
from bisect import bisect_left
import json
import math
from pathlib import Path

import contact_draws
import glide_flight
from glide_draws import metric, pair_draws, read_draws

WINDOW = .300
MAX_INTERVAL = .080
JUMP = 100.
TIME_TOLERANCE = .0001  # Callback ages are logged to 0.1 ms or better.


def _ms(seconds):
    return round(seconds*1000, 3)


def _delta(p, q):
    """Vector from native observation p to observation q."""
    x, y, z = [b-a for a,b in zip(p,q)]
    return dict(dx=round(x,3), dy=round(y,3), dz=round(z,3),
                horizontal=round(math.hypot(x,z),4), vertical=round(abs(y),4),
                distance=round(math.dist(p,q),4))


def _sample(d, origin):
    return dict(frame=d.frame, time=d.stamp, qpc=d.now, elapsed_ms=_ms(d.now-origin),
                serial=d.serial, epoch=d.epoch, hp=d.hp, pos=list(d.actor))


def _metrics(deltas):
    return {key:metric([d[key] for d in deltas])
            for key in ('horizontal','vertical','distance')}


def _timing(t, confirmation):
    if confirmation is None:
        return 'unknown'
    if abs(t-confirmation)<=TIME_TOLERANCE:
        return 'ambiguous'
    return 'before' if t<confirmation else 'after'


def _motion(draws, start, end, confirmation):
    rows = [d for d in draws if start<=d.now<=end]
    steps, gaps, jumps = [], [], []
    for a,b in zip(rows,rows[1:]):
        delta = _delta(a.actor,b.actor)
        first, last = _timing(a.now,confirmation),_timing(b.now,confirmation)
        phase = first if first == last else ('across_confirmation' if
                 (first,last)==('before','after') else 'ambiguous')
        item = dict(previous_frame=a.frame, frame=b.frame,
                    interval_ms=_ms(b.now-a.now), phase=phase,
                    **delta)
        if b.frame!=a.frame+1 or not 0<b.now-a.now<=MAX_INTERVAL:
            # A movement through a trace gap is not a single observed jump.
            gaps.append(dict(**item,missing_frames=b.frame-a.frame-1))
        else:
            steps.append(item)
            if delta['distance']>JUMP:
                jumps.append(item)
    return dict(draws=len(rows), first_ms=_ms(rows[0].now-start) if rows else None,
                last_ms=_ms(rows[-1].now-start) if rows else None,
                edge_coverage=bool(rows and rows[0].now-start<=MAX_INTERVAL and
                                   end-rows[-1].now<=MAX_INTERVAL),
                samples=[_sample(d,start) for d in rows], steps=steps, gaps=gaps,
                step_metrics=_metrics(steps), jump_count=len(jumps) if steps else None,
                jumps=jumps, airborne_draws=sum(d.actor[1]>glide_flight.HIGH for d in rows)
                if rows else None)


def _neighbors(g, host, times, start):
    """Show both actual host observations, without interpolating between them."""
    i = bisect_left(times,g.now)
    if i<len(times) and times[i]==g.now:
        indices = [i]
    else:
        indices = [i-1,i]
    nearby = []
    for k in indices:
        if 0<=k<len(host) and abs(host[k].now-g.now)<=MAX_INTERVAL:
            h = host[k]
            nearby.append(dict(host=_sample(h,start), host_minus_guest_ms=_ms(h.now-g.now),
                               **_delta(h.actor,g.actor)))
    bracket = (len(nearby)==2 and host[i].frame==host[i-1].frame+1 and
               times[i]-times[i-1]<=MAX_INTERVAL)
    return dict(host_neighbors=nearby, bracketed=bracket,
                exact_time=len(nearby)==1 and nearby[0]['host_minus_guest_ms']==0.)


def _pre_confirmation(row, host, guest, start):
    contact = row['touch_ground']
    landing = row.get('landing_qpc')
    origin = contact.get('qpc') if contact else row['guest_ground']['qpc']
    result = dict(reference='contact' if contact else 'guest_ground',
                  start_qpc=origin, end_qpc=landing, samples=[],
                  peak_offset=None, ambiguous_draws=[], missing_intervals=[])
    if origin is None or landing is None:
        return dict(result,status='unavailable')
    if origin>=landing:
        return dict(result,status='no_interval')
    reference = contact['pos'] if contact else row['guest_ground']['pos']
    times = [h.now for h in host]
    previous = None
    for g in guest:
        if abs(g.now-landing)<=TIME_TOLERANCE or (contact and abs(g.now-origin)<=TIME_TOLERANCE):
            result['ambiguous_draws'].append(_sample(g,start))
            continue
        if not origin<=g.now<landing:
            continue
        if previous and (g.frame!=previous.frame+1 or g.now-previous.now>MAX_INTERVAL):
            result['missing_intervals'].append([previous.frame,g.frame])
        point = dict(guest=_sample(g,start), after_reference_ms=_ms(g.now-origin),
                     before_confirmation_ms=_ms(landing-g.now),
                     offset=_delta(reference,g.actor), **_neighbors(g,host,times,start))
        result['samples'].append(point)
        previous = g
    if result['samples']:
        result['peak_offset'] = max(result['samples'],key=lambda x:x['offset']['distance'])
        result['edge_coverage'] = (result['samples'][0]['after_reference_ms']<=_ms(MAX_INTERVAL)
                                   and result['samples'][-1]['before_confirmation_ms']<=_ms(MAX_INTERVAL))
    return dict(result,status='observed' if result['samples'] else 'no_draws')


def _audit(row, host, guest, pairs):
    touch = row['touch_ground']
    landing = row['landing']
    a,b = row['host_ground'],row['guest_ground']
    result = dict(route=row['route'], variant=row['variant'], start=row['start'],
                  arrival_status=row['arrival_status'], arrival_delay_ms=row['arrival_delay_ms'],
                  host_ground=a, guest_ground=b, drop_serial=row['drop_serial'],
                  contact_serial=touch['serial'] if touch else None,
                  confirmation_serial=landing['serial'] if landing else None,
                  confirmation_status=row['confirmation_status'],
                  extra_airborne_draws=row['extra_airborne_draws'],
                  worst_extra_gap_y=row['worst_extra_gap_y'], ambiguities=[],
                  host=None, guest=None, pairs=[], paired_samples=0,
                  paired=_metrics([]), pre_confirmation=None)
    reasons = result['ambiguities']
    if not a or not b:
        reasons.extend(name+'_ground_missing' for name,point in [('host',a),('guest',b)] if not point)
        return result
    if not a['epoch'] or a['epoch']!=b['epoch'] or not a['hp'] or not b['hp']:
        reasons.append('landing_identity_unverified')
        return result
    epoch = a['epoch']
    start = max(a['qpc'],b['qpc'])
    end = start+WINDOW
    result.update(window_start_qpc=start,window_end_qpc=round(end,6))
    def usable(d):
        return d.epoch==epoch and d.hp>0
    def inside(d):
        return start<=d.now<=end
    views = []
    for name,draws,ground in [('host',host,a),('guest',guest,b)]:
        # Bracket samples may include an already landed draw just before the
        # common window. Only draws inside it enter the step and pair counts.
        bounded = [d for d in draws if ground['qpc']<=d.now<=end+MAX_INTERVAL]
        if any(not usable(d) for d in bounded if inside(d)):
            reasons.append(name+'_identity_or_health_change')
        active = [d for d in bounded if usable(d)]
        views.append(active)
        motion = _motion(active,start,end,row.get('landing_qpc'))
        result[name] = motion
        if not motion['edge_coverage']:
            reasons.append(name+'_partial_window')
        if motion['gaps']:
            reasons.append(name+'_draw_gaps')
    for h,g in pairs:
        if not (inside(h) and inside(g) and usable(h) and usable(g)):
            continue
        result['pairs'].append(dict(host_frame=h.frame,guest_frame=g.frame,
                                    host=list(h.actor),guest=list(g.actor),
                                    host_elapsed_ms=_ms(h.now-start),guest_elapsed_ms=_ms(g.now-start),
                                    skew_ms=_ms(g.now-h.now),**_delta(h.actor,g.actor)))
    result['paired_samples'] = len(result['pairs'])
    result['paired'] = _metrics(result['pairs'])
    if not result['pairs']:
        reasons.append('no_pairs_within_10_ms')
    if row['extra_airborne_draws'] is None:
        reasons.append('flight_draws_missing')
    # A guest can still draw a pre-landing pose after the contact callback.
    # Retain these observations separately from the post-ground window.
    pre_guest = views[1]
    if touch and touch.get('qpc') is not None:
        upper = row.get('landing_qpc',end)
        pre_guest = [g for g in guest if usable(g) and
                     touch['qpc']-TIME_TOLERANCE<=g.now<=upper+TIME_TOLERANCE]
    pre = _pre_confirmation(row,views[0],pre_guest,start)
    result['pre_confirmation'] = pre
    if pre['status'] in ('unavailable','no_draws'):
        reasons.append('pre_confirmation_'+pre['status'])
    if pre['ambiguous_draws'] or pre['missing_intervals'] or pre.get('edge_coverage') is False:
        reasons.append('pre_confirmation_incomplete')
    return result


def analyze(folder):
    """Return JSON-compatible results for every recorded flight in one hunt."""
    folder = Path(folder)
    flight = glide_flight.analyze(folder)
    contacts = contact_draws.analyze(folder,flight['windows'])
    host,guest = [read_draws(folder/(seat+'.txt')) for seat in ('HunterA','HunterB')]
    pairs = list(pair_draws(host,guest)) if host and guest else []
    rows = [_audit(r,host,guest,pairs) for r in contacts['flights']]
    return dict(scope='The first 300 ms from the later of the two native ground observations. '
                'Positions are actor XYZ at HUD draws, independent of marker and packet coordinates. '
                'Pairs are mutual nearest within 10 ms in the same epoch. Steps over 100 world units '
                'in 3D count as jumps only across adjacent draws at most 80 ms apart. This threshold '
                'does not establish an animation or a gameplay action. Extra airborne draws exceed '
                'Y 1800 between host and guest arrival. The pre-confirmation offset measures guest '
                'movement from its initial contact or ground reference. Neighboring host draws are '
                'separate, non-simultaneous observations and do not enter paired statistics. '
                'Missing observations cannot rule out excursions between draws.',
                window_ms=_ms(WINDOW), jump_threshold=JUMP, max_step_interval_ms=_ms(MAX_INTERVAL),
                max_pair_skew_ms=10, flights=rows,
                missing_ground=sum(not r['host_ground'] or not r['guest_ground'] for r in rows),
                unassigned_contacts=contacts['unassigned_contacts'])


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path,help='Archived hunt folder with HunterA.txt and HunterB.txt')
    print(json.dumps(analyze(parser.parse_args().folder),indent=2,allow_nan=False))
