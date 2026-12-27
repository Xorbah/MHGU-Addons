"""Audit native flight poses in a paired archive or the current Cairn logs.

python -B verify_cairn_live.py [Live | lab-root | pair-directory] [--pair spruce] [--summary]
No clients, report files or temporary copies are created.
"""
from bisect import bisect_left
from collections import Counter
import csv
from io import StringIO
import json
import math
from pathlib import Path

import glide_flight as route
from glide_draws import read_draws, metric, nearest
from tandem_motion import _records, _flight, _same, _evidence, _air_commit
from verify_summit_live import _windows, _origin, _guest_events, _air, _report_draw, _xyz, _ms

from field_paths import LAB_ROOT as LAB
TAGS={b'[glide]',b'[glide-flight]',b'[glide-hold]',b'[flight-lift]',b'[flight-retry]',
      b'[hop-source]',b'[hop-check]',b'[migration]',b'[touch-check]',b'[touch-ground]',
      b'[crest-air]',b'[valley-hold]',b'[valley-resume]',b'[field]'}


class _Snapshot:
    """Use a stable byte limit and discard incomplete final records in running logs."""
    def __init__(self,path,limit):
        with path.open('rb') as stream:
            raw=stream.read(limit)
        self.incomplete=bool(raw and not raw.endswith(b'\n'))
        if self.incomplete:raw=raw[:raw.rfind(b'\n')+1]
        parts=[]
        for line in raw.splitlines():
            words=line.split(None,2)
            if len(words)>1 and words[1] in TAGS:parts.append(line)
        self.text=b'\n'.join(parts).decode('utf-8',errors='replace')

    def open(self,**kwargs):return StringIO(self.text)
    def read_text(self,**kwargs):return self.text


def _pair_name(value):
    if not value or any(not (c.isalnum() or c in '_-') for c in value):
        raise ValueError('Expected a pair directory prefix such as spruce')
    return value


def _paths(folder,pair='cairn'):
    pair=_pair_name(pair)
    p=Path(folder)
    if p.name=='log.txt':p=p.parent
    if p.name in (pair+'0',pair+'1'):p=p.parent
    if (p/'HunterA.txt').is_file() or (p/'HunterB.txt').is_file() or p.name.lower()=='live':
        return p/'HunterA.txt',p/'HunterB.txt',p/'actions.csv'
    if (p/'Live').is_dir():return _paths(p/'Live',pair)
    return p/(pair+'0')/'log.txt',p/(pair+'1')/'log.txt',p/(pair+'0')/'actions.csv'


def _actions(path,host):
    if not path.is_file():return []
    frames={r.frame:r for r in host}
    actions=[]
    with path.open('rb') as stream:
        data=stream.read(path.stat().st_size)
    for row in csv.DictReader(StringIO(data[:data.rfind(b'\n')+1].decode('utf-8-sig',errors='replace'))):
        if not (row.get('host_frame') or '').isdigit() or not (row.get('host_act') or '').isdigit():
            continue
        h=frames.get(int(row['host_frame']))
        if h:actions.append((h,int(row['host_act'])))
    return actions


def _observations(snapshot):
    sources={};areas=[];special=[]
    for line in snapshot.open():
        w=line.split()
        if len(w)<3:continue
        if w[1]=='[hop-source]' and int(w[4])==route.TRAVEL:
            sources[int(w[2])]=dict(before=float(w[6]),pos=[float(w[10]),float(w[8]),float(w[11])],
                                     hp=int(w[13]))
        elif w[1]=='[field]' and 'monster' in w and 'hunter' in w:
            areas.append((int(w[2]),int(w[w.index('monster')+1])))
        elif w[1] in ('[crest-air]','[valley-hold]','[valley-resume]'):
            special.append(w)
    return sources,areas,special


def _near(v,x,y,z,r,height):
    return abs(v[1]-y)<=height and math.hypot(v[0]-x,v[2]-z)<=r


def _site(v):
    if _near(v,11515,78,1910,100,55):return 'southern_valley'
    if _near(v,13520,-95,-3655,115,65):return 'summit_valley'
    for name,test in [('area5',route._launch),('north',route._north_start),
                      ('boundary',route._boundary_start),('parallel',route._parallel_start),
                      ('valley',route._launch_two),('area4',route._launch_four)]:
        if test(v):return name
    return 'unknown'


def _destination(v):
    if _near(v,8720,-85,-400,180,90):return 'west'
    if _near(v,0,-318,2358,850,130):return 'valley'
    for name,test in [('area2',route._arrival),('north',route._north_end),
                      ('boundary',route._boundary_end),('parallel',route._parallel_end),
                      ('west_area2',route._west_two)]:
        if test(v):return name
    return 'unknown'


def _classify(approach,landing,method):
    p=approach.actor if approach else None
    q=landing.actor if landing else None
    a,b=_site(p) if p else 'unknown',_destination(q) if q else 'unknown'
    name='unknown';variant=None
    if a=='area5' and b in ('area2','west'):
        name='5->2';variant='native' if b=='area2' else b
    elif ((a in ('boundary','parallel','north') and b==a) or
          (a in ('valley','southern_valley','summit_valley') and b=='valley')):
        name='2->1';variant=a
    elif a=='area4' and b in ('west','west_area2'):
        name='4->2';variant='west'
    return dict(name=name,variant=variant,origin=a,destination=b,start=p,end=q,
                origin_evidence=method,approach_serial=approach.serial if approach else None)


def _approach(index,calls,actions,k,lift):
    if not k:return None,'missing'
    start=_origin(index,calls,k,int(lift[6]) if lift else None)
    if start and _site(start.actor)!='unknown':return start,'travel_callbacks'
    # Older captures may have no armed callbacks at these routes. The
    # sampled action table can show the host already walking to takeoff.
    run=[]
    for h,act in reversed(actions):
        if h.serial>=k:continue
        if act!=route.TRAVEL or index[k].published-h.published>2.5:break
        run.append(h)
    if run:return run[-1],'host_action_poll'
    return (start or index.get(k-1)),'last_available_approach'


def _ground(index,low,limit):
    if not low:return None,'not_observed'
    prev=index.get(low.serial-1)
    if prev and prev.actor[1]-low.actor[1]>2000:return low,'steep_drop'
    # A low point on a continuous descent is still in flight. Use a
    # measured endpoint, never the first draw under the high threshold.
    rows=[index[k] for k in range(low.serial,min(low.serial+36,limit)) if k in index]
    for h in rows:
        if _destination(h.actor)!='unknown':return h,'landing_gate'
    for a,b,c in zip(rows,rows[1:],rows[2:]):
        if a.actor[1]<1100 and all(math.dist(a.actor,h.actor)<150 for h in (b,c)):
            return a,'unclassified_level_segment'
    return None,'not_observed'


def _air_evidence(c,index,frames):
    if not c:return None
    h=index.get(c['serial']);g=frames.get(c['frame'])
    draw=_report_draw(h,g)
    same=bool(draw and draw['same_publication'] and g.now>=h.published+c['age']-.000051)
    written=_air_commit(c['commit'],h)
    return dict(serial=c['serial'],repeat=bool(c['repeat']),committed=written,draw=draw,
                first_draw_verified=bool(written and same and draw['xyz']<=.03))


def _interval(host,guest,ht,gt,index,begin,end):
    """Include all guest actor draws, even when tracing stopped in the air."""
    draws=guest[bisect_left(gt,begin):bisect_left(gt,end)]
    same=[];timed=[];missing=0;offsets=Counter()
    for g in draws:
        h=index.get(g.serial)
        if _same(h,g):
            same.append((math.dist(g.actor,h.actor),abs(g.actor[1]-h.actor[1]),g.frame,h.serial))
        else:missing+=1
        u=host[nearest(ht,g.now)]
        if abs(g.now-u.now)<=.010001 and u.epoch==g.epoch and u.hp==g.hp and g.hp:
            timed.append((math.dist(g.actor,u.actor),abs(g.actor[1]-u.actor[1]),
                          g.frame,u.serial,_ms(u.now-g.now)))
            offsets[str(u.serial-g.serial) if _same(h,g) else 'unpaired']+=1
    peak=max(timed,key=lambda x:x[1]) if timed else None
    return dict(draws=len(draws),without_fresh_match=missing,
                same_publication_xyz=metric([x[0] for x in same]),same_publication_y=metric([x[1] for x in same]),
                timed_xyz=metric([x[0] for x in timed]),timed_y=metric([x[1] for x in timed]),
                timed_serial_offsets=dict(offsets),timed_peak_y=dict(guest_frame=peak[2],host_serial=peak[3],
                skew_ms=peak[4],gap=round(peak[1],3)) if peak else None)


def _special_events(tags,calls,index,frames,issues):
    events=[]
    for w in tags:
        k=int(w[2]);kind=w[1][1:-1]
        e=dict(kind=kind,serial=k,previous=int(w[4]),age_ms=_ms(float(w[w.index('age')+1])))
        if kind=='valley-hold':
            e['state_only']=True
        else:
            c=next((r for r in calls if r['serial']==k and r['move']==1 and not r['repeat']),None)
            e['air']=_air_evidence(c,index,frames)
            if kind=='crest-air':
                e.update(middle=int(w[6]),path=bool(int(w[8])),owner=bool(int(w[10])))
                valid=e['previous']+1==e['middle']==k-1 and e['path'] and e['owner']
            else:
                prev=index.get(e['previous']);h=index.get(k)
                e.update(gap_ms=_ms(float(w[6])),move=int(w[10]))
                valid=bool(prev and h and abs(_ms(h.published-prev.published)-e['gap_ms'])<=.01 and e['move']==1)
            e['verified']=bool(valid and e['air'] and e['air']['first_draw_verified'])
            if not e['verified']:issues.append(dict(kind='unverified_'+kind,serial=k))
        events.append(e)
    return events


def _landing(ground,report,guest,gt,frames,index,calls,landed,checks,touches,limit):
    result=dict(ground=ground.serial if ground else None,status='missing_ground',verified=False)
    if not ground:return result
    n=ground.serial
    check=next((k for k in sorted(checks) if n<=k<min(n+8,limit)),None)
    begin=check or n
    touch=touches.get(begin)
    early=bisect_left(gt,ground.published)
    arrival=next((g for g in guest[early:bisect_left(gt,ground.published+2.)]
        if g.epoch==ground.epoch and g.hp==ground.hp and abs(g.actor[1]-ground.actor[1])<=150
        and math.dist(g.actor[::2],ground.actor[::2])<=850),None)
    m=next((w for w in landed if begin<=int(w[3])<min(limit,n+25)),None)
    end=int(m[3]) if m else None
    updates=[c for c in calls if end and begin<=c['serial']<=end]
    unique=list(dict.fromkeys(c['serial'] for c in updates))
    duration=None
    if (updates and unique[0]==begin and unique[-1]==end and begin in index and end in index):
        duration=_ms(index[end].published+updates[-1]['age']-index[begin].published-updates[0]['age'])
    committed=bool(m and end in index and int(m[5])==route.TRAVEL and
                   int(m[13])==int(m[15])==index[end].hp==ground.hp and
                   math.dist(_xyz(m,'at'),index[end].actor)<.10)
    stable=bool(committed and duration is not None and duration>=64.899 and len(unique)>=3 and
        all(a<b for a,b in zip(unique,unique[1:])) and updates[-1]['move']==2 and
        all(c['move']==0 for c in updates[:-1]))
    applied=frames.get(updates[-1]['frame']) if updates and updates[-1]['move']==2 else None
    after=_report_draw(index.get(end),applied)
    verified=bool(stable and after and after['same_publication'] and after['xyz']<=.03 and
                  applied.now>=index[end].published+updates[-1]['age']-.000051)
    if m and not verified:report['issues'].append(dict(kind='unverified_landing',serial=end))
    touch_pose=None
    touch_verified=bool(touch and begin in index and int(touch[4])==index[begin].hp and
                        math.dist(_xyz(touch,'at'),index[begin].actor)<.03)
    if touch_verified:
        i=bisect_left(gt,index[begin].published+float(touch[6])-.000006)
        if i<len(guest):touch_pose=_report_draw(index[begin],guest[i])
    first=guest[early] if early<len(guest) else None
    result.update(status='verified' if verified else 'unverified_landing' if m else 'no_confirmation',
        verified=verified,confirmation=end,stable=stable,confirmed_pose=committed,confirmed_draw=after,
        first_guest_after_publication=_report_draw(ground,first),first_checked_ground=check,
        distinct_updates=unique,confirmation_ms=duration,arrival=_report_draw(ground,arrival),
        touch_write=bool(touch),touch_target_verified=touch_verified,first_draw_after_touch=touch_pose,
        extra_high_draws=sum(g.actor[1]>route.HIGH for g in
            guest[bisect_left(gt,ground.now):bisect_left(gt,arrival.now)]) if arrival else None)
    return result


def analyze(folder=LAB,pair='cairn'):
    """Read an archive or the specified lab pair, e.g. analyze(pair='spruce')."""
    hp,gp,table=_paths(folder,pair)
    report=dict(scope='Native guest and owner actor draws. Same-publication comparison requires a '
        'fresh reference with matching serial, epoch, clock and HP. Timed comparisons use the nearest '
        'host draw within 10 ms. Flight summaries cover active callbacks, while each window also '
        'includes uncorrected or stale actor draws through the first owner ground publication. '
        'A missing frame is never credited as a successful correction. Location gates identify '
        'routes, independently of whether a correction ran. Current logs may end mid-flight.',
        coverage={},departures=[],landings=[],flight={},retry={},fallback=[],windows=[],special=[],issues=[],
        coverage_gaps=[])
    issues=report['issues']
    paths=[hp,gp]
    for p in paths:
        if not p.is_file():issues.append(dict(kind='missing_log',name=str(p)))
    if issues:return report
    sizes=[p.stat().st_size for p in paths]
    owner,remote=[_Snapshot(p,n) for p,n in zip(paths,sizes)]
    host,guest=read_draws(owner),read_draws(remote)
    index={h.serial:h for h in host if h.serial}
    frames={g.frame:g for g in guest}
    ht=[h.now for h in host];gt=[g.now for g in guest]
    report['coverage']=dict(host_draws=len(host),guest_draws=len(guest),
        source_pair=pair if hp.name=='log.txt' else None,
        epochs=sorted({h.epoch for h in index.values()}),snapshot_bytes=sizes,
        partial_final_line=[owner.incomplete,remote.incomplete])
    if not index or not guest:
        issues.append(dict(kind='missing_actor_draws'))
        return report
    if len(index)!=sum(bool(h.serial) for h in host) or len(report['coverage']['epochs'])>1:
        issues.append(dict(kind='ambiguous_session'))
        return report
    sources,host_areas,_=_observations(owner)
    _,guest_areas,tags=_observations(remote)
    actions=_actions(table,host)
    calls,lifts,hops,checks,touches,landed,retries,holds=_guest_events(remote)
    retry,flight=_flight(_records(remote),index,frames,lambda h,g:_evidence(h,g,host,ht))
    details,fallback=_air(calls,host,index,frames,issues)
    flight.update(details)
    report.update(flight=flight,retry=retry,fallback=fallback)
    report['special']=_special_events(tags,calls,index,frames,issues)
    windows=list(_windows(host,sources,lifts))
    report['coverage'].update(travel_sources=len(sources),lift_checks=len(lifts),
        landing_writes=len(landed),retry_attempts=len(retries),holds=len(holds),excursions=len(windows))
    for i,(edge,high,low) in enumerate(windows):
        limit=windows[i+1][1].serial if i+1<len(windows) else max(index)+1
        k=edge.serial if edge else None
        w=lifts.get(k);r=hops.get(k);src=sources.get(k)
        a=index.get(k-1) if k else None
        c=next((u for u in calls if u['serial']==k),None)
        g=frames.get(c['frame']) if c else None
        drawn=_report_draw(edge,g)
        observed=next((u for u in guest if _same(edge,u)),None) if edge else None
        draw=drawn or _report_draw(edge,observed)
        start,method=_approach(index,calls,actions,k,w)
        ground,reason=_ground(index,low,limit)
        label=_classify(start or a,ground,method)
        begin=(edge or high).published
        end=ground.published if ground else min(host[-1].now,index[limit].published if limit in index else host[-1].now)
        cap=ground.serial if ground else limit
        group=[x for x in calls if (k or high.serial)<=x['serial']<cap and x['move']==1]
        first_air=_air_evidence(group[0],index,frames) if group else None
        last_air=_air_evidence(group[-1],index,frames) if group else None
        used=bool(int(w[12])) if w else None
        source_ok=bool(a and src and abs(a.actor[1]-src['before'])<.03 and
            math.dist(edge.actor,src['pos'])<.03 and edge.hp==src['hp']==a.hp)
        proof=bool(source_ok and w and r and c and a.serial==int(w[4]) and
            int(w[8])==int(w[10])==c['path']==1 and c['move']==0 and c['repeat']==0 and
            int(r[24])==int(r[26])==edge.hp and abs(float(w[20])-edge.actor[1])<.03 and
            abs(float(w[18])-float(r[16]))<.03 and 0<=c['age']<=.05005 and
            abs(float(r[8])-c['age'])<=.000051 and g and g.now>=edge.published+c['age']-.000051)
        verified=bool(used and proof and drawn and drawn['same_publication'] and drawn['y']<=.03 and
                      abs(float(w[18])-edge.actor[1])<.03)
        if used and not verified:issues.append(dict(kind='unverified_lift',serial=k))
        crest=next((u for u in report['special'] if u['kind']=='crest-air' and u['middle']==k),None)
        departure=dict(route=label,serial=k,first_high=high.serial,
            previous=a.actor if a else None,owner=edge.actor if edge else None,
            rise=round(edge.actor[1]-a.actor[1],3) if edge and a else None,
            source_verified=source_ok,armed=int(w[6]) if w else None,used=used,
            first_approach=start.serial if start else None,path=bool(int(w[8])) if w else None,
            owner_agrees=bool(int(w[10])) if w else None,
            callback_age_ms=_ms(c['age']) if c else None,native_y=float(w[14]) if w else None,
            regular_y=float(w[16]) if w else None,final_y=float(w[18]) if w else None,
            draw=draw,first_draw_after_callback=drawn,verified_lift=verified,
            first_air=first_air['serial'] if first_air else None,first_air_evidence=first_air,
            air_on_next=bool(k and first_air and first_air['serial']==k+1),
            missed_step_recovered=bool(crest and crest['verified']),
            first_guest_after_publication=_report_draw(edge,guest[bisect_left(gt,begin)])
                if edge and begin<=gt[-1] else None)
        report['departures'].append(departure)
        landing=_landing(ground,report,guest,gt,frames,index,calls,landed,checks,touches,limit)
        landing.update(route=label,first_high=high.serial,first_low=low.serial if low else None,
                       ground_evidence=reason)
        report['landings'].append(landing)
        def areas(rows,timeline):
            by_frame={d.frame:d.now for d in timeline}
            result=[]
            for frame,area in rows:
                when=by_frame.get(frame)
                if when and begin-2.0<=when<=end+1.5 and (not result or result[-1]!=area):
                    result.append(area)
            return result
        visible=[_air_evidence(x,index,frames) for x in group if not x['repeat']]
        gaps=[]
        if not edge:gaps.append('missing_takeoff')
        if not ground:gaps.append('open_flight')
        if label['name']=='unknown' and ground:gaps.append('unclassified_route')
        if not verified and not departure['missed_step_recovered']:
            gaps.append('lift_declined' if used is False else 'lift_unverified')
        if not visible:gaps.append('no_air_commit')
        if any(not u['first_draw_verified'] for u in visible):gaps.append('unverified_air_draw')
        if last_air and ground and cap-1>last_air['serial']:gaps.append('untracked_tail')
        if ground and not landing['verified']:gaps.append(landing['status'])
        if gaps:report['coverage_gaps'].append(dict(first=k,reasons=gaps))
        report['windows'].append(dict(route=label,first=k,last=ground.serial if ground else None,
            complete=bool(edge and ground),area_reads=dict(host=areas(host_areas,host),guest=areas(guest_areas,guest)),
            first_air=first_air,last_air=last_air,air_updates=len(visible),
            verified_first_air_draws=sum(v['first_draw_verified'] for v in visible),
            missing_first_air_draws=[u['serial'] for u in visible if not u['first_draw_verified']],
            holds=sum(bool(x['repeat']) for x in group),
            retries=[x['serial'] for x in retry['events'] if (k or high.serial)<=x['serial']<cap],
            untracked_tail_publications=max(0,cap-1-last_air['serial']) if last_air and ground else None,
            all_draws=_interval(host,guest,ht,gt,index,begin,end)))
    report['coverage'].update(unpaired_lift_checks=sorted(set(lifts)-{d['serial'] for d in report['departures']}),
        unpaired_landing_writes=sorted({int(w[3]) for w in landed}-{d.get('confirmation') for d in report['landings']}),
        verified_lifts=sum(d['verified_lift'] for d in report['departures']),
        verified_landings=sum(d['verified'] for d in report['landings']))
    return report


def summary(report):
    return dict(coverage=report['coverage'],issues=report['issues'],coverage_gaps=report['coverage_gaps'],
        retry={k:report['retry'].get(k) for k in ('attempts','advanced','newer_publications',
            'verified_new_draws','unchanged_holds','unmatched')},
        flights=[dict(name=w['route']['name'],variant=w['route']['variant'],first=d['serial'],
            lift=d['used'],verified_lift=d['verified_lift'],missing_step=d['missed_step_recovered'],
            draw_y=d['draw']['y'] if d['draw'] and d['draw']['same_publication'] else None,
            air=w['air_updates'],verified_draws=w['verified_first_air_draws'],tail=w['untracked_tail_publications'],
            retry=w['retries'],ground=l['ground'],landed=l.get('confirmation'),status=l['status'],
            same_publication_y=w['all_draws']['same_publication_y'],timed_y=w['all_draws']['timed_y'])
            for w,d,l in zip(report['windows'],report['departures'],report['landings'])],
        special=report['special'])


if __name__=='__main__':
    import argparse
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('folder',nargs='?',type=Path,default=LAB)
    cli.add_argument('--pair',type=_pair_name,default='cairn',metavar='PREFIX',
                     help='Read PREFIX0/log.txt and PREFIX1/log.txt from the lab (default cairn)')
    cli.add_argument('--summary',action='store_true')
    args=cli.parse_args()
    result=analyze(args.folder,pair=args.pair)
    print(json.dumps(summary(result) if args.summary else result,indent=2,allow_nan=False))
