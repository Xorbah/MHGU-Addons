"""Audit a native Trek attempt against contiguous owner frames and paired draw samples."""
from pathlib import Path
import argparse, csv, json, math, statistics
import peer_trace

def readlines(path):
    with path.open(encoding='utf8',errors='replace') as stream:
        yield from stream

def marks(path):
    request=None
    for line in readlines(path):
        if '[trek-ai] ' in line:
            items=line.split('[trek-ai] ',1)[1].split()
            def read(k):return items[items.index(k)+1]
            request=dict(frame=int(read('f')),action=int(read('request')),flags=read('flags'),
                         source=int(read('from')),logical=int(read('logical')),chosen=int(read('chosen')),
                         hp=int(read('hp')),target=list(map(float,items[-3:])))
            continue
        if '[trek] ' not in line:continue
        s=line.split('[trek] ',1)[1].split()
        if s[0] not in ('begin','step','end','cancel'):continue
        def val(k):return s[s.index(k,2)+1]
        j=s.index('p')+1
        ai=None
        if s[0]=='begin':
            if request and (request['frame'],request['source'],request['chosen'],request['hp'])==(
                    int(val('f')),int(val('from')),int(val('to')),int(val('hp'))):
                ai=request
            request=None
        yield dict(ai=ai,event=s[0],reason=s[1],frame=int(val('f')),actor=val('en'),id=int(val('id')),
                   serial=int(val('serial')),cmd=val('act'),source=int(val('from')),goal=int(val('to')),
                   p=list(map(float,s[j:j+3])),joined=int(val('road')),station=float(val('s')),
                   left=float(val('left')),hp=int(val('hp')))

def draws(path):
    for line in readlines(path):
        if '[glide] ' not in line:continue
        s=line.split('[glide] ',1)[1].split()
        if len(s)!=17:continue
        yield int(s[0]),int(s[2]),int(s[3]),list(map(float,s[8:11]))

def stat(v):
    if not v:return None
    v=sorted(v)
    return {'n':len(v),'mean':round(statistics.mean(v),2),'p95':round(v[int(.95*(len(v)-1))],2),
            'max':round(v[-1],2)}

def inspect(rows,owner,peer):
    first,last=rows[0],rows[-1]
    steps=[r for r in rows if r['event'] in ('begin','step')]
    p=[s['p'] for s in steps];a,b=steps[0]['frame'],steps[-1]['frame']
    same=all(all(r[k]==first[k] for k in ('actor','id','serial','cmd','goal','source')) for r in rows)
    skipped=sum(y['frame']!=x['frame']+1 for x,y in zip(steps,steps[1:]))
    xz=[math.hypot(x[0]-y[0],x[2]-y[2]) for x,y in zip(p,p[1:])]
    dy=[abs(x[1]-y[1]) for x,y in zip(p,p[1:])]
    joined=[s['station'] for s in steps if s['joined']]
    direction=1 if first['source']>first['goal'] else -1
    expected={5:0.,4:15235.204483,2:31830.687108,1:47724.736975}
    through=[k for k,v in expected.items() if joined and min(joined)-110<=v<=max(joined)+110]
    if direction<0:through.reverse()
    arrived=bool(joined) and abs(joined[-1]-expected[first['goal']])<=110
    continuity=(not skipped and same and first['cmd']=='0002' and max(xz,default=0)<=160 and max(dy,default=0)<=100)
    complete=bool(continuity and arrived and last['event']=='end' and steps[-1]['reason']=='arrived'
                  and min(r['hp'] for r in steps)>0 and len(steps)>=2 and first['source']!=first['goal']
                  and direction*(joined[-1]-joined[0])>0)
    pubs={(epoch,n):xyz for f,epoch,n,xyz in owner if a<=f<=b}
    matches=[(f,n,xyz,math.dist(pubs[epoch,n],xyz)) for f,epoch,n,xyz in peer if (epoch,n) in pubs]
    peer_steps=[math.dist(x[2],y[2]) for x,y in zip(matches,matches[1:]) if y[0]==x[0]+1]
    terminal_delta=None
    if last['event']=='cancel' and 'p' in last:
        q=last['p']
        terminal_delta=dict(frame=last['frame'],position=q,frame_gap=last['frame']-b,
                            horizontal=round(math.hypot(q[0]-p[-1][0],q[2]-p[-1][2]),2),
                            vertical=round(abs(q[1]-p[-1][1]),2))
    return dict(ai_request=first.get('ai'),cancel_sample=terminal_delta,origin=first['source'],destination=first['goal'],event=last['event'],reason=last['reason'],
        frames=[a,b],samples=len(p),unchanged_actor_and_action=same,nonconsecutive_steps=skipped,
        start=p[0],finish=p[-1],horizontal_distance=round(sum(xz),1),step=stat(xz),height_step=stat(dy),
        on_road_samples=len(joined),stations_visited=through,route_units_remaining=steps[-1]['left'],
        arrival_verified=complete,owner_published=len(pubs),paired_native_error=stat([m[-1] for m in matches]),
        paired_publications=len(set(m[1] for m in matches)),
        peer_native_step=stat(peer_steps),peer_intervals_over_160=sum(d>160 for d in peer_steps))

def replication(result,actions,guest):
    """Measure the actual guest animation, independently of the chart marker."""
    a,b=result['frames']
    with actions.open(encoding='utf8',newline='') as stream:
        rows=[r for r in csv.DictReader(stream) if a<=int(r['host_frame'])<=b and r['host_act']=='2']
    running=[r for r in rows if r['guest_act']=='2']
    if not running:
        return {'guest_run_samples':0,'continuous_sampled_run':False}
    lo,hi=int(running[0]['host_frame']),int(running[-1]['host_frame'])
    gaps=[r for r in rows if lo<=int(r['host_frame'])<=hi and r['guest_act']!='2']
    ticks=[int(r['host_frame']) for r in running]
    end_lag=b-hi
    yaw=[]
    if guest:
        start,end=int(running[0]['guest_frame']),int(running[-1]['guest_frame'])
        for line in readlines(guest):
            if '[trek-peer] f ' not in line:continue
            f=line.split('[trek-peer] f ',1)[1].split()
            if start<=int(f[0])<=end:
                h=int(f[f.index('owner')+1]);g=int(f[f.index('yaw')+1])
                yaw.append(abs(((g-h+32768)%65536)-32768)*360/65536)
    largest_gap=max((y-x for x,y in zip(ticks,ticks[1:])),default=0)
    return dict(sampled_host_run=len(rows),guest_run_samples=len(running),
        guest_action_breaks=len(gaps),first_guest_run_delay_frames=lo-a,
        guest_run_ended_early_frames=end_lag,max_sample_gap_frames=largest_gap,
        heading_error_degrees=stat(yaw),
        continuous_sampled_run=bool(len(running)>=2 and not gaps and lo-a<=12 and end_lag<=12 and largest_gap<=15))

def peer_runs(path):
    """Guest steering ran only if the game already had a native live 2/0 action."""
    if not path:return
    for line in readlines(path):
        if '[trek-peer] f ' not in line:continue
        yield peer_trace.parse_hint(line.split('[trek-peer] ',1)[1])

def native_window(result,serial,owner,peer,hints):
    """Independently join both native frame streams, without filling in a missing sample."""
    a,b=result['frames']
    pairs,diag=peer_trace.join(a,b,serial,owner,peer,hints)
    next_publication=sum(row[5] for row in pairs)
    if not pairs:return dict(native_guest_frames=0,native_guest_run_verified=False,peer_evidence=diag)
    gaps=sum(y[0]!=x[0]+1 for x,y in zip(pairs,pairs[1:]))
    start,stop=pairs[0],pairs[-1]
    distinct=not diag['identity_conflicts']
    ordered=all(0<=y[1]-x[1]<=6 for x,y in zip(pairs,pairs[1:]))
    complete=(distinct and ordered and len(pairs)>=12 and gaps==0 and
              0<=start[1]-a<=6 and 0<=b-stop[1]<=6)
    return dict(native_guest_frames=len(pairs),native_guest_range=[start[0],stop[0]],
                native_guest_frame_breaks=gaps,next_publication_at_draw=next_publication,
                native_guest_host_range=[start[1],stop[1]],peer_evidence=diag,
                native_guest_run_verified=complete)

def report(host,guest,actions=None):
    owner=list(draws(host));peer=list(draws(guest)) if guest else []
    groups=[]
    for row in marks(host):
        if row['event']=='begin':groups.append([row])
        elif groups and groups[-1][-1]['event'] not in ('cancel','end'):groups[-1].append(row)
    data=[inspect(rows,owner,peer) for rows in groups]
    if guest:
        hints=list(peer_runs(guest))
        for r,rows in zip(data,groups):
            r.update(native_window(r,rows[0]['serial'],owner,peer,hints))
    if actions:
        for r in data:r.update(replication(r,actions,guest))
    return data

if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('owner',type=Path);cli.add_argument('guest',type=Path,nargs='?')
    cli.add_argument('--actions',type=Path)
    opt=cli.parse_args()
    data=report(opt.owner,opt.guest,opt.actions)
    print(json.dumps(data,indent=2,allow_nan=False))
    guest_required=opt.guest or opt.actions
    raise SystemExit(0 if data and all(s['arrival_verified'] and
        not s.get('peer_evidence',{}).get('identity_conflicts') and
        (s.get('continuous_sampled_run',False) or s.get('native_guest_run_verified',False)
         or not guest_required) for s in data) else 1)
