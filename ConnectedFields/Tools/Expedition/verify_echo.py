"""Offline ground replay checks for Reef. No game writes or frame simulation."""
from bisect import bisect_left
from copy import deepcopy
import json
import math
import os
from pathlib import Path
import subprocess
import tempfile

from glide_draws import read_draws
from hop_reads import _batches
from verify_arrivals import HERE, ROOT, _sha

HARNESS = r'''
#include <assert.h>
#include <math.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include "replica.h"
#include "migration.h"
#include "echo.h"

int main(void){
    (void)follow_sample;(void)migration;
    unsigned trial,n;
    while(scanf("%u %u",&trial,&n)==2){
        EchoHistory history={0};
        for(unsigned i=0;i<n;i++){
            FieldSample p={0};
            unsigned epoch,action,hp,matched,agree,owner;
            float guest[3];
            double now;
            assert(scanf("%u %u %u %u %u %u %lf %lf %u %u %u %f %f %f %f %f %f",
                &epoch,&p.serial,&p.id,&p.health,&hp,&action,&p.time,&now,&matched,&agree,&owner,
                p.pos,p.pos+1,p.pos+2,guest,guest+1,guest+2)==17);
            bool ok=echo_step(&history,epoch,p,now,action,guest,hp,matched,agree,owner);
            if(ok || history.started)printf("%u %u %u %u %u\n",trial,p.serial,(unsigned)ok,
                                          history.anchor.serial,history.nearby.serial);
        }
    }
    return ferror(stdin);
}
'''


def _recording(folder):
    # Use the same contiguous interval even if the hunt continues afterwards.
    def window(r):
        return '[10:13:35' <= r.stamp < '[10:13:53'
    host = {r.serial:r for r in read_draws(folder/'HunterA.txt') if window(r)}
    guest = [r for r in read_draws(folder/'HunterB.txt') if window(r)]
    times = [g.now for g in guest]
    assert all(k in host for k in range(20925,21377))
    # This capture's independently read host action field, sampled sparsely.
    # Use the closest control frame and verify both brackets at each approval.
    actions = {frame:reads[0x0c337570][1][0]&65535
               for frame,_,reads in _batches(folder/'HunterA.txt')
               if 29400<=frame<=29910 and 0x0c337570 in reads}
    frames = sorted(actions)
    entries = {}
    for line in (folder/'HunterB.txt').read_text(errors='replace').splitlines():
        if '[replica-check]' not in line or not '[10:13:35'<=line[:9]<'[10:13:53':
            continue
        w=line.split()
        k=int(w[2])
        if not 20925<=k<=21376:
            continue
        h=host[k]
        age=float(w[4])
        now=h.published+age
        g=guest[bisect_left(times,now)]
        gap=float(w[6])
        valid,bridge=bool(int(w[12])),int(w[14])
        assert k not in entries and int(w[18])==h.hp
        # The log always records the pre-write norm. When a regular correction
        # has already been applied, its direction is approximated by the draw.
        # Rejected bridge checks instead retain their actual unmodified XYZ.
        pos=list(g.actor)
        length=math.dist(pos,h.actor)
        if valid and abs(length-gap)>.1:
            if length>0:
                pos=[x+(y-x)*gap/length for x,y in zip(h.actor,pos)]
            else:
                pos=[h.actor[0]+gap,*h.actor[1:]]
        if bridge in (1,2):
            assert not valid and abs(length-gap)<.1 and 0<=g.now-now<=.050
        idx=bisect_left(frames,h.frame)
        bracket=frames[idx-1:idx+1]
        closest=min(bracket,key=lambda t:abs(h.frame-t))
        entries[k]=dict(epoch=h.epoch,serial=k,id=7,health=h.hp,hp=int(w[16]),
            action=actions[closest],tx=h.published,now=now,matched=(valid and not bridge) or bridge==1,
            agree=bool(int(w[10])),owner=True,host=list(h.actor),guest=pos,bridge=bridge,
            guest_frame=g.frame,host_frame=h.frame,control_actions=[actions[t] for t in bracket],
            gap=gap,guest_skew_ms=round((g.now-now)*1000,3),modeled=False)
    # The second run fills only missing, independently drawn close matches.
    # Draw QPC is an upper bound on callback time. Marker proximity does not
    # prove receipt at that earlier callback. Keep these in a separate result.
    extended=dict(entries)
    for g in guest:
        k=g.serial
        if k in extended or not 20925<=k<=21376 or not g.fresh:
            continue
        h=host[k]
        gap=math.dist(h.actor,g.actor)
        if not (g.epoch==h.epoch and g.published==h.published and g.hp==h.hp and
                0<=g.now-h.published<.05 and gap<20 and math.dist(g.packet,h.actor)<100 and
                math.dist(g.chart,h.actor)<.03):
            continue
        t=min(frames,key=lambda f:abs(f-h.frame))
        extended[k]=dict(epoch=h.epoch,serial=k,id=7,health=h.hp,hp=g.hp,action=actions[t],
            tx=h.published,now=g.now,matched=True,agree=True,owner=True,host=list(h.actor),
            guest=list(g.actor),bridge=0,guest_frame=g.frame,host_frame=h.frame,
            control_actions=[actions[t]],gap=round(gap,3),guest_skew_ms=None,modeled=True)
    return entries,dict(sorted(extended.items()))


def _cases(logged,extended):
    trials={'logged':list(logged.values()),'modeled':list(extended.values())}
    # Each mutation starts with the complete lead-in to the first approval.
    pilot=[r for r in logged.values() if r['serial']<=21063]
    assert [r['serial'] for r in pilot[-2:]]==[21062,21063]
    def case(name):
        trials[name]=deepcopy(pilot)
        return trials[name]
    case('one_observation').pop()
    case('unmatched_start')[-2]['matched']=False
    case('marker_lost')[-1]['agree']=False
    case('missing_owner')[-1]['owner']=False
    case('missing_initial_marker')[-2]['agree']=False
    case('changed_identity')[-1]['id']+=1
    case('changed_epoch')[-1]['epoch']+=1
    case('changed_hp')[-1]['hp']+=1
    case('changed_owner_hp')[-1]['health']-=1
    case('takeoff')[-1]['action']=0x6402
    case('changed_action')[-1]['action']=7687
    case('airborne_host')[-1]['host'][1]+=500.
    case('airborne_guest')[-1]['guest'][1]+=500.
    case('moving_owner')[-1]['host'][0]+=30.
    case('owner_discontinuity')[-1]['host'][0]+=1200.
    case('missed_sample')[-1]['serial']+=1
    case('same_serial')[-1]=deepcopy(pilot[-2])
    case('same_publication_clock')[-1]['tx']=pilot[-2]['tx']
    case('future')[-1]['now']=pilot[-1]['tx']-.001
    case('stale')[-1]['now']=pilot[-1]['tx']+.051
    case('stale_confirmation')[-1].update(now=pilot[-2]['now']+.081,tx=pilot[-2]['tx']+.081)
    case('off_anchor')[-1]['guest'][0]+=100.
    trials['no_older_evidence']=deepcopy(pilot[-3:])
    for r in case('one_old_position')[:-3]:
        r['matched']=r['serial']==20946
    for r in case('unsupported_history')[:-3]:
        r['agree']=False
    for r in case('unrelated_historical_hp')[:-3]:
        r['hp']+=1
    return trials


def _run(trials):
    rows=[]
    for index,trial in enumerate(trials.values()):
        rows.append([index,len(trial)])
        for r in trial:
            rows.append([r['epoch'],r['serial'],r['id'],r['health'],r['hp'],r['action'],r['tx'],
                r['now'],int(r['matched']),int(r['agree']),int(r['owner']),*r['host'],*r['guest']])
    text=''.join(' '.join(map(str,r))+'\n' for r in rows)
    env=os.environ.copy()
    env.setdefault('ZIG_GLOBAL_CACHE_DIR',str(ROOT.parent/'zig-global-cache'))
    env.setdefault('ZIG_LOCAL_CACHE_DIR',str(ROOT.parent/'zig-local-cache'))
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        src,exe=Path(tmp)/'echo.c',Path(tmp)/'echo.exe'
        src.write_text(HARNESS)
        subprocess.run([str(ROOT.parent/'windows-tools/ziglang/zig.exe'),'cc','-std=c11','-O0',
            '-UNDEBUG','-Wall','-Wextra','-Werror','-I',str(HERE),str(src),'-o',str(exe)],
            cwd=ROOT,env=env,check=True)
        out=subprocess.run([str(exe)],input=text,text=True,stdout=subprocess.PIPE,check=True)
    results={name:[] for name in trials}
    for line in out.stdout.splitlines():
        i,k,ok,anchor,near=map(int,line.split())
        results[list(trials)[i]].append(dict(serial=k,approved=bool(ok),anchor=anchor,near=near))
    return results


def replay(folder):
    """Return policy eligibility, not a prediction of post-correction movement."""
    if not __debug__:
        raise RuntimeError('Ground replay requires assertions')
    logged,extended=_recording(Path(folder))
    trials=_cases(logged,extended)
    results=_run(trials)
    for name,events in results.items():
        if name not in ('logged','modeled'):
            assert not any(r['approved'] for r in events),name
    def summary(name,d):
        accepted=[]
        for event in results[name]:
            if not event['approved']:
                continue
            k=event['serial']
            a,b=d[k-1],d[k]
            assert a['bridge']==1 and b['bridge']==2 and not a['modeled'] and not b['modeled']
            assert len(set(a['control_actions']+b['control_actions']))==1
            event.update(first=k-1,age_ms=round(1000*(b['now']-b['tx']),3),
                confirmation_ms=round(1000*(b['now']-a['now']),3),
                anchor_age_ms=round(1000*(a['tx']-d[event['anchor']]['tx']),3),
                gaps=[a['gap'],b['gap']],guest_frames=[a['guest_frame'],b['guest_frame']],
                action=b['action'],guest=b['guest'],host=b['host'])
            accepted.append(k)
        return accepted
    actual=summary('logged',logged)
    modeled=summary('modeled',extended)
    assert actual and modeled
    return dict(scope='Offline eligibility on the fixed Reef combat interval. Logged checks supply '
        'callback ages, direct agreement and pre-write distances. For untouched rejected bridge ticks '
        'the next native guest draw reproduces the logged pre-write gap within 0.1. For already adjusted '
        'near ticks only the radial distance is logged, so direction is estimated from the next draw. '
        'Prior matching is inferred from normal acceptance and bridge entry. Actions use nearby bracketed '
        'control reads. Owner actor/status agreement and substitute identity are assumed. The modeled '
        'run additionally fills missing near checks from fresh chart and actor pairs using draw time and '
        'assumed prior marker receipt. Neither run simulates the effect of a correction on later inputs.',
        policy=_sha(HERE/'echo.h'),test=_sha(Path(__file__)),actual_approvals=actual,
        modeled_approvals=modeled,logged_callbacks=len(logged),modeled_additions=len(extended)-len(logged),
        events=results['logged'],modeled_events=results['modeled'],negative_tests=list(trials)[2:])


if __name__=='__main__':
    import sys
    print(json.dumps(replay(sys.argv[1] if len(sys.argv)>1 else
        HERE.parents[1]/'Review/Expedition/Settle/Reef'),indent=2,allow_nan=False))
