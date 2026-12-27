"""Offline comparison of the release and a strictly gated Tandem rise variant."""
from bisect import bisect_left
import json
import math
import os
from pathlib import Path
import subprocess
import tempfile

from glide_draws import read_draws
from verify_arrivals import HERE, ROOT, _sha, _sources

LIVE=HERE.parents[1]/'Review/Expedition/Tandem/Live'

HEAD=r'''
#include <assert.h>
#include <stdint.h>
#include <stdbool.h>
#include <math.h>
#include <stdio.h>
#include "replica.h"
#include "migration.h"
#include "arrivals.h"
#include "glide.h"
#include "ascent.h"

/* Additional evidence for the observed out-of-band rise only. This
   function is compiled into a temporary offline test executable. */
static bool measured_step(const Migration *prior,const FlightHistory *trail,
                          FieldSample p,const float native[3]){
    FieldSample a=prior->last,g=prior->ground;
    bool origin=near_gate(g.pos,32100,790,-13000,4500,600) ||
                area_two_launch(g.pos)==ROUTE_PARALLEL;
    if(!origin || g.id!=p.id || g.health!=p.health || !g.serial ||
       !(g.time<a.time && p.time-g.time>=.35 && p.time-g.time<2.5) ||
       prior->armed<12 || separation(a.pos,g.pos)>320.f ||
       fabsf((p.pos[1]-a.pos[1])-369.51f)>.03f ||
       hypotf(p.pos[0]-a.pos[0],p.pos[2]-a.pos[2])>.03f ||
       separation(native,a.pos)>24.f)return false;
    for(unsigned k=2;k<=3;k++){
        FieldSample b=trail->path[(p.serial-k)%FLIGHT_SAMPLES];
        if(!b.serial || b.serial+1!=a.serial || b.health!=p.health || b.id!=p.id ||
           !(a.time-b.time>=.015 && a.time-b.time<=.080) ||
           separation(b.pos,a.pos)>30.f || fabsf(b.pos[1]-a.pos[1])>12.f)return false;
        a=b;
    }
    return true;
}
'''

TAIL=r'''
int main(void){
    (void)follow_sample;(void)pose_current;(void)hop_origin;(void)flight_seen;
    (void)flight_repeat;(void)retry_flight;
    unsigned epoch,count,edge,flights=0;
    while(scanf("%u %u %u",&epoch,&count,&edge)==3){
        FlightHistory history={0};
        Migration trip={0};
        unsigned proposals=0;
        for(unsigned i=0;i<count;i++){
            FieldSample p={.id=7};
            unsigned checks;
            assert(scanf("%u %u %lf %f %f %f %u",&p.serial,&p.health,&p.time,
                         p.pos,p.pos+1,p.pos+2,&checks)==7);
            flight_note(&history,epoch,11,12,p,GU_TRAVEL);
            for(unsigned j=0;j<checks;j++){
                float guest[3];
                unsigned path,match,move,owner;
                double now;
                assert(scanf("%lf %u %u %u %u %f %f %f",&now,&path,&match,&move,&owner,
                             guest,guest+1,guest+2)==8);
                Migration before=trip;
                int decision=field_travel(&trip,p,now,GU_TRAVEL,guest,true,match);
                assert(decision==(int)move);
                #define CHECK(fn,m,h,q,t,pos,hp,seen,ok) fn(&(m),&trip,&(h),epoch,q,t,GU_TRAVEL,pos,hp,seen,ok)
                bool current=CHECK(takeoff_step,before,history,p,now,guest,p.health,path,owner);
                bool probe=CHECK(proposed_step,before,history,p,now,guest,p.health,path,owner);
                assert(!current && probe==(p.serial==edge));
                if(p.serial==edge+1)assert(decision==TRAVEL_AIR && trip.airborne);
                if(!probe)continue;
                ++proposals;
                assert(!trip.airborne && trip.rising==1 && decision==TRAVEL_NONE);
                printf("%u %u %u\n",edge,before.armed,trip.armed);
                assert(!CHECK(proposed_step,before,history,p,now,guest,p.health,0,1));
                assert(!CHECK(proposed_step,before,history,p,now,guest,p.health,1,0));
                assert(!CHECK(proposed_step,before,history,p,now,guest,p.health-1,1,1));
                assert(!CHECK(proposed_step,before,history,p,p.time+.051,guest,p.health,1,1));
                assert(!proposed_step(&before,&trip,&history,epoch,p,now,2050,guest,p.health,1,1));
                Migration changed=before;
                changed.ground.pos[0]=0.f;
                assert(!CHECK(proposed_step,changed,history,p,now,guest,p.health,1,1));
                FlightHistory missing=history;
                missing.path[(edge-2)%FLIGHT_SAMPLES]=(FieldSample){0};
                assert(!CHECK(proposed_step,before,missing,p,now,guest,p.health,1,1));
                missing=history;
                missing.path[(edge-3)%FLIGHT_SAMPLES].pos[1]+=60.f;
                assert(!CHECK(proposed_step,before,missing,p,now,guest,p.health,1,1));
                float far[3]={guest[0]+45.f,guest[1],guest[2]};
                assert(!CHECK(proposed_step,before,history,p,now,far,p.health,1,1));
                /* The ordinary 335..365 band stays intact. The nearby
                   366-unit negative control must not start passing. */
                for(unsigned x=0;x<4;x++){
                    FieldSample q=p;
                    if(x==0)q.pos[1]=before.last.pos[1]+349.17f;
                    if(x==1)q.pos[1]=before.last.pos[1]+366.f;
                    if(x==2)q.pos[1]=before.last.pos[1]+376.29f;
                    if(x==3)q.pos[0]+=1.f;
                    FlightHistory test=history;
                    test.path[edge%FLIGHT_SAMPLES]=q;
                    Migration next=trip;next.last=q;
                    bool approved=proposed_step(&before,&next,&test,epoch,q,now,GU_TRAVEL,
                                                guest,q.health,true,true);
                    assert(approved==(x==0));
                }
            }
        }
        assert(proposals==1 && trip.airborne);
        ++flights;
    }
    assert(flights==2 && !ferror(stdin));
    return 0;
}
'''


def _source():
    # Compile the original and an independent copy with only the height
    # predicate varied. No header or generated game code is rewritten.
    raw=(HERE/'ascent.h').read_text()
    body=raw[raw.index('static bool takeoff_step('):raw.index('static bool retry_flight(')]
    gate='dy>=335.f && dy<=365.f'
    assert body.count(gate)==1
    body=body.replace('takeoff_step(','proposed_step(',1)
    return HEAD+body.replace(gate,'(('+gate+') || measured_step(prior,trail,p,native))')+TAIL


def analyze(folder=LIVE):
    if not __debug__:
        raise RuntimeError('Departure replay requires assertions')
    folder=Path(folder)
    host={g.serial:g for g in read_draws(folder/'HunterA.txt')}
    guest=read_draws(folder/'HunterB.txt')
    times=[g.now for g in guest]
    source=_sources(folder)
    calls,lifts,hops={},{},{}
    with (folder/'HunterB.txt').open(errors='replace') as stream:
        for line in stream:
            if '[glide-flight]' in line:
                w=line.split()
                calls.setdefault(int(w[2]),[]).append((float(w[4]),*map(int,w[6::2])))
            elif '[flight-lift]' in line or '[hop-check]' in line:
                w=line.split()
                table=lifts if w[1]=='[flight-lift]' else hops
                table[int(w[2])]=w
    data,results=[],[]
    for start,edge,route in ((5717,5747,'5->2'),(7547,7577,'2->1 parallel')):
        epoch=host[start].epoch
        data.append([epoch,edge-start+2,edge])
        for k in range(start,edge+2):
            h=host[k]
            assert h.epoch==epoch and h.hp==host[start].hp
            data.append([k,h.hp,h.published,*h.actor,len(calls.get(k,[]))])
            for age,seen,match,repeat,move in calls.get(k,[]):
                now=h.published+age
                g=guest[bisect_left(times,now)]
                assert g.hp==h.hp and 0<=g.now-now<.1
                pos=list(g.actor)
                owner=1
                if k==edge:
                    a=host[k-1];w=lifts[k];r=hops[k]
                    assert len(calls[k])==1 and int(w[4])==a.serial and int(w[6])==30
                    assert int(w[8])==seen==match==1 and int(w[12])==move==repeat==0
                    assert int(r[4])==25602 and int(r[6])==0 and float(r[8])==age
                    assert h.actor[1]==float(w[20]) and float(w[18])==g.actor[1]==float(r[16])
                    assert a.actor[::2]==h.actor[::2] and source[k]['before']==a.actor[1]
                    assert math.dist(h.actor,source[k]['pos'])<.03
                    assert g.fresh and g.serial==k and g.epoch==epoch and g.published==h.published
                    owner=int(w[10])
                    radius=float(r[20])
                    scale=radius/math.dist(g.actor[::2],h.actor[::2])
                    pos=[h.actor[j]+(g.actor[j]-h.actor[j])*scale for j in range(3)]
                    pos[1]=float(r[12])
                    results.append(dict(route=route,serial=k,previous=k-1,first_armed=start,
                        host_frame=h.frame,guest_frame=g.frame,rise=round(h.actor[1]-a.actor[1],3),
                        previous_y=a.actor[1],target_y=h.actor[1],guest_y=g.actor[1],
                        observed_error=round(h.actor[1]-g.actor[1],3),
                        logged_native_y=pos[1],logged_native_xz=radius,owner_agrees=bool(owner),
                        on_path=bool(seen),age_ms=round(age*1000,3),current=False,proposed=True))
                if k==edge+1:
                    assert g.fresh and g.serial==k and g.epoch==epoch and g.published==h.published
                    assert move==1 and math.dist(h.actor,g.actor)<.03
                    results[-1].update(caught_up=k,catchup_ms=round(1000*(g.now-first_draw),3))
                if k==edge:
                    first_draw=g.now
                data.append([now,seen,match,0 if repeat else move,owner,*pos])
    text=''.join(' '.join(map(str,row))+'\n' for row in data)
    env=os.environ.copy()
    env.setdefault('ZIG_GLOBAL_CACHE_DIR',str(ROOT.parent/'zig-global-cache'))
    env.setdefault('ZIG_LOCAL_CACHE_DIR',str(ROOT.parent/'zig-local-cache'))
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        src,exe=Path(tmp)/'compare.c',Path(tmp)/'compare.exe'
        src.write_text(_source())
        subprocess.run([str(ROOT.parent/'windows-tools/ziglang/zig.exe'),'cc','-std=c11','-O0',
            '-UNDEBUG','-Wall','-Wextra','-Werror','-I',str(HERE),str(src),'-o',str(exe)],
            cwd=ROOT,env=env,check=True)
        lines=subprocess.run([str(exe)],input=text,text=True,stdout=subprocess.PIPE,check=True).stdout.splitlines()
    assert [list(map(int,l.split())) for l in lines]==[[5747,30,31],[7577,30,31]]
    return dict(scope='Offline comparison only. No game policy changed. Recorded callback ages, owner '
        'positions and ground-step agreement. The native horizontal radius is projected along the guest '
        'draw direction. Prior identity matching and continuous travel are assumed. Only the height '
        'predicate differs between compiled copies. Runtime consequences have not been measured.',
        policy=_sha(HERE/'ascent.h'),test=_sha(Path(__file__)),flights=results,
        negative_tests=['no_path','no_owner','different_hp','stale','wrong_action','unknown_origin',
            'missing_ground','moving_ground','guest_far','rise_366','rise_376_29','horizontal_motion'],
        ordinary_positive=349.17)


if __name__=='__main__':
    print(json.dumps(analyze(),indent=2,allow_nan=False))
