"""Replay the recorded Shoal residuals, independently of any game installation."""
from copy import deepcopy
import json
import math
import os
from pathlib import Path
import subprocess
import tempfile

from glide_draws import read_draws
from verify_arrivals import HERE, ROOT, _sha

CAPTURE = HERE.parents[1]/'Review/Expedition/Settle/Shoal'
FRAMES = {6712:21564,6714:21566,6715:21567,6717:21569,8591:23441,8595:23444,8596:23445}

HARNESS = r'''
#include <assert.h>
#include <math.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include "replica.h"
#include "migration.h"
#include "arrivals.h"
#include "glide.h"
#include "touchdown.h"
#include "settle.h"
#include "runout.h"

typedef struct {
    Migration before,after;
    FlightHistory path;
    FieldSample p;
    double now;
    uint32_t epoch,action,hp,repeated;
    float pos[3];
    bool corroborated,seen,owner;
} Input;

static int decide(const Input *c){
    return landing_runout(&c->before,&c->after,&c->path,c->epoch,c->p,c->now,c->action,
                          c->pos,c->hp,c->corroborated,c->seen,c->owner,c->repeated);
}

static void control(const char *name,Input c,int expected){
    int got=decide(&c);
    if(got!=expected)fprintf(stderr,"%s got %d expected %d\n",name,got,expected);
    assert(got==expected);
    printf("control %s %d\n",name,got);
}

static void high_controls(Input original){
    Input c=original;c.seen=false;control("no_path",c,0);
    c=original;c.owner=false;control("unverified_collision",c,0);
    c=original;c.pos[1]=c.p.pos[1]+331.f;control("above_parallel_range",c,0);
    c=original;c.pos[1]=c.p.pos[1]-150.f;control("below_parallel",c,0);
    c=original;c.pos[0]=c.p.pos[0]+100.f;control("east_of_approach",c,0);
    c=original;c.pos[2]+=40.f;control("outside_parallel_line",c,0);
    c=original;c.pos[0]=c.p.pos[0]-240.f;c.pos[2]=c.p.pos[2]+71.f;
    control("long_parallel_step",c,0);
    c=original;c.before.ground.pos[0]=14980.f;c.before.ground.pos[1]=-71.f;
    c.before.ground.pos[2]=-3386.f;control("wrong_launch",c,0);
    c=original;c.now=c.p.time+.051;control("stale_intermediate",c,0);
    c=original;c.after.stable=c.before.stable;control("not_advancing",c,0);
}

static void ground_controls(Input original){
    Input c=original;c.corroborated=false;c.seen=true;control("marker_missing",c,0);
    c=original;c.owner=false;control("owner_disagrees",c,0);
    c=original;c.action=2050;control("ended_travel",c,0);
    c=original;c.before.departed=true;control("new_departure",c,0);
    c=original;c.before.landed=c.after.landed=0.;control("no_landing",c,0);
    c=original;c.epoch++;control("different_epoch",c,0);
    c=original;c.hp--;control("changed_hp",c,0);
    c=original;c.before.ground.id++;control("unrelated_actor",c,0);
    c=original;c.now=c.p.time+.061;control("stale_ground",c,0);
    c=original;c.now=c.p.time-.001;control("future_ground",c,0);
    c=original;c.before.landed=c.after.landed=c.now-.251;control("expired_native",c,0);
    c=original;c.path.path[c.p.serial%FLIGHT_SAMPLES]=(FieldSample){0};control("missing_tip",c,0);
    c=original;c.path.path[c.before.last.serial%FLIGHT_SAMPLES].health--;
    control("changed_previous_hp",c,0);
    c=original;c.pos[0]=c.p.pos[0]+32.f;c.pos[2]=c.p.pos[2];control("near",c,0);
    c.pos[0]=c.p.pos[0]+450.f;c.pos[1]=c.p.pos[1]+100.f;control("outer_limit",c,2);
    c.pos[0]+=.5f;control("too_far",c,0);
    c=original;c.pos[1]=c.p.pos[1]+101.f;control("native_vertical",c,0);
    c=original;c.before.last.pos[0]+=85.f;
    c.path.path[c.before.last.serial%FLIGHT_SAMPLES]=c.before.last;control("fast_owner",c,0);
    c=original;c.before.ground.pos[0]=0.f;c.before.ground.pos[1]=-318.f;c.before.ground.pos[2]=2358.f;
    c.before.last=c.before.ground;c.p.pos[0]=0.f;c.p.pos[1]=-318.f;c.p.pos[2]=2358.f;
    c.after.last=c.p;c.after.ground=c.before.ground;c.pos[0]=-120.f;c.pos[1]=-318.f;c.pos[2]=2358.f;
    c.path.path[c.before.last.serial%FLIGHT_SAMPLES]=c.before.last;
    c.path.path[c.p.serial%FLIGHT_SAMPLES]=c.p;control("valley",c,0);
    c=original;c.before=c.after;c.now+=.003;
    assert(field_travel(&c.after,c.p,c.now,c.action,c.pos,true,true)==TRAVEL_NONE);
    control("first_repeat",c,2);
    c.repeated=c.p.serial;control("second_repeat",c,0);
}

static FieldSample sample(void){
    FieldSample s={.id=7};
    assert(scanf("%u %u %lf %f %f %f",&s.serial,&s.health,&s.time,s.pos,s.pos+1,s.pos+2)==6);
    return s;
}

int main(void){
    (void)follow_sample;(void)pose_current;(void)hop_origin;(void)flight_repeat;(void)flight_seen;
    unsigned pre,marker,seen,owner,high,index;
    double start;
    while(scanf("%u %u %u %u %u %u %lf",&index,&pre,&marker,&seen,&owner,&high,&start)==7){
        Input c={.action=GU_TRAVEL,.corroborated=marker,.seen=seen,.owner=owner};
        assert(scanf("%u %lf %f %f %f",&c.epoch,&c.now,c.pos,c.pos+1,c.pos+2)==5);
        FieldSample ground=sample();
        for(unsigned i=0;i<FLIGHT_SAMPLES;i++){
            c.p=sample();flight_note(&c.path,c.epoch,11,12,c.p,c.action);
        }
        c.hp=c.p.health;
        FieldSample prev=c.path.path[(c.p.serial-1)%FLIGHT_SAMPLES];
        c.before=(Migration){.ground=ground,.last=prev,.contact=prev.time};
        if(pre){
            c.before.armed=4;c.before.airborne=true;c.before.stable=1;
            c.before.first=ground.time;c.before.high=high;c.before.settling=start;
        }else c.before.landed=start;
        c.after=c.before;
        int move=field_travel(&c.after,c.p,c.now,c.action,c.pos,true,marker||seen);
        assert(move==TRAVEL_NONE);
        bool contact=first_contact(&c.before,&c.after,&c.path,c.epoch,c.p,c.now,c.action,
                                   c.pos,c.hp,seen,owner);
        bool align=c.before.settling && settle_step(&c.before,&c.after,&c.path,c.epoch,c.p,
                         c.now,c.action,c.pos,c.hp,seen,owner);
        assert(!contact);
        int decision=align ? -1 : decide(&c);
        printf("step %u %u %d %u\n",index,c.p.serial,decision,c.after.stable);
        if(c.p.serial==8591)high_controls(c);
        if(c.p.serial==6714)ground_controls(c);
        if(c.p.serial==8595){
            Input late=c;late.before.landed=late.after.landed=late.now-1.20;
            control("extended_parallel",late,2);
            late.before.landed=late.after.landed=late.now-1.251;
            control("expired_parallel",late,0);
        }
    }
    return ferror(stdin);
}
'''


def _fixture():
    host = {r.serial:r for r in read_draws(CAPTURE/'HunterA.txt')}
    guest = {r.frame:r for r in read_draws(CAPTURE/'HunterB.txt')}
    checks,starts,high = {},{},{}
    for line in (CAPTURE/'HunterB.txt').read_text(errors='replace').splitlines():
        if not any(tag in line for tag in ('[replica-check]','[settle-check]','[glide-flight]','[touch-check]')):
            continue
        w = line.split()
        k = int(w[2])
        if w[1]=='[glide-flight]' and k in (6713,8592):
            assert int(w[12])==2
            starts[k] = host[k].published+float(w[4])
        elif w[1]=='[touch-check]' and k in (6711,8590):
            assert int(w[22])==1
            starts[k] = host[k].published+float(w[4])
            high[k] = int(w[10])
        elif k in FRAMES and w[1] in ('[settle-check]','[replica-check]'):
            assert k not in checks
            checks[k] = w
    assert checks.keys()==FRAMES.keys()
    rows = {}
    for k,frame in FRAMES.items():
        h,g,w = host[k],guest[frame],checks[k]
        pre = w[1]=='[settle-check]'
        assert g.epoch==h.epoch and g.hp==h.hp==1301
        if pre:
            assert int(w[4])==k-1 and int(w[6])==2 and int(w[22])==(k==6712)
            age,marker,seen,owner = float(w[8]),False,bool(int(w[10])),bool(int(w[12]))
            pos = list(map(float,w[14:17]))
            assert math.dist(list(map(float,w[18:21])),h.actor)<.03
            anchor,start = (6626,6711) if k==6712 else (8516,8590)
            if k==8591:
                assert math.dist(g.actor,pos)<.03
        else:
            assert int(w[16])==int(w[18])==h.hp and int(w[12])==0
            age,marker,seen,owner = float(w[4]),bool(int(w[10])),False,True
            pos = list(g.actor)
            assert abs(math.dist(pos,h.actor)-float(w[6]))<.06
            anchor=start=6713 if k<8000 else 8592
        now = h.published+age
        assert 0 <= g.now-now < .04
        path = [host[i] for i in range(k-7,k+1)]
        assert all(s.epoch==h.epoch and s.hp==h.hp for s in path+[host[anchor]])
        rows[k]=dict(serial=k,epoch=h.epoch,now=now,pre=pre,marker=marker,seen=seen,
            owner=owner,owner_observed=pre,high=high.get(start,0),start=starts[start],
            since_start_ms=round((now-starts[start])*1000,3),age_ms=round(age*1000,3),
            host=list(h.actor),host_frame=h.frame,guest=pos,guest_frame=frame,
            draw_skew_ms=round((g.now-now)*1000,3),source='settle-check' if pre else 'next native draw',
            history=[[s.serial,s.hp,s.published,*s.actor] for s in [host[anchor],*path]])
    return rows


def _run(rows):
    data=[]
    for index,r in enumerate(rows):
        data.append([index,int(r['pre']),int(r['marker']),int(r['seen']),int(r['owner']),r['high'],
                     r['start'],r['epoch'],r['now'],*r['guest']])
        data.extend(r['history'])
    text=''.join(' '.join(map(str,r))+'\n' for r in data)
    env=os.environ.copy()
    env.setdefault('ZIG_GLOBAL_CACHE_DIR',str(ROOT.parent/'zig-global-cache'))
    env.setdefault('ZIG_LOCAL_CACHE_DIR',str(ROOT.parent/'zig-local-cache'))
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        src,exe=Path(tmp)/'runout.c',Path(tmp)/'runout.exe'
        src.write_text(HARNESS)
        subprocess.run([str(ROOT.parent/'windows-tools/ziglang/zig.exe'),'cc','-std=c11','-O0',
            '-UNDEBUG','-Wall','-Wextra','-Werror','-I',str(HERE),str(src),'-o',str(exe)],
            cwd=ROOT,env=env,check=True)
        return subprocess.run([str(exe)],input=text,text=True,stdout=subprocess.PIPE,check=True).stdout


def replay():
    """Return JSON-compatible policy decisions for the archived hunt and controls."""
    if not __debug__:
        raise RuntimeError('Runout replay requires assertions')
    measured=_fixture()
    rows=list(measured.values())
    for k in (6715,8596):
        r=deepcopy(measured[k])
        last=measured[k-1]
        r['guest']=[x+y-z for x,y,z in zip(r['guest'],last['host'],last['guest'])]
        r['source']='synthetic one-step residual'
        r['guest_frame']=None
        rows.append(r)
    controls={}
    for line in _run(rows).splitlines():
        w=line.split()
        if w[0]=='control':
            assert w[1] not in controls
            controls[w[1]]=int(w[2])
            continue
        assert w[0]=='step'
        index,k,decision,stable=map(int,w[1:])
        row=rows[index]
        assert k==row['serial'] and 'decision' not in row
        row.update(decision=decision,stable=stable,dxz=round(math.dist(row['guest'][::2],row['host'][::2]),3),
                   dy=round(row['guest'][1]-row['host'][1],3))
        del row['history']
    assert [r['decision'] for r in rows]==[-1,2,0,2,1,2,0,2,2]
    assert len(controls)==33
    return dict(scope='Shoal retrospective decisions. Each case reconstructs flight state immediately '
        'before a recorded callback using the confirmed landing or the prior settling transition and '
        'eight owner publications. Intermediate poses come from settle-check. Post-confirmation poses '
        'use the next native draw with the same pre-write gap within 0.06 units. Unlogged owner status '
        'agreement, substitute IDs, continuing travel and prior matching are assumed. The two synthetic '
        'cases subtract only the preceding guest error and assume unchanged next native displacement. '
        'These are sensitivity checks, not observations of a corrected game. A decision of -1 indicates '
        'the existing settle correction took priority.',
        policy=_sha(HERE/'runout.h'),test=_sha(Path(__file__)),measured=rows[:-2],modeled=rows[-2:],
        negative_tests=[name for name,d in controls.items() if not d],
        positive_controls=[name for name,d in controls.items() if d])


if __name__=='__main__':
    print(json.dumps(replay(),indent=2,allow_nan=False))
