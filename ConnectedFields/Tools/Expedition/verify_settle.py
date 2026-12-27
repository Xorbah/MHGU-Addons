"""Replay the short interval between collision and confirmed monster landing."""
from bisect import bisect_left
import json
import math
import os
from pathlib import Path
import subprocess
import tempfile

from contact_draws import _events
from glide_draws import read_draws
from verify_arrivals import HERE, ROOT, _sha

BASE = HERE.parents[1]/'Review/Expedition/Landing'
# First armed, first settling and confirmed landing publications in the logs.
FLIGHTS = [
    ('Seventh',7634,7714,7716,'north',[7715]),
    ('Seventh',5916,6002,6004,'5->2',[]),
    ('Second',5421,5510,5513,'5->2',[5511,5512]),
    ('Fifth',4529,4610,4612,'5->2',[4611]),
    ('Sixth',7546,7608,7611,'5->2',[7610]),
    ('Fourth',7150,7230,7232,'5->2',[]),
    ('Live',6515,6596,6598,'5->2',[]),
    ('Fifth',4849,4938,4940,'valley',[]),
    ('Live',6747,6860,6862,'valley',[]),
]

HARNESS = r'''
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <math.h>
#include <stdio.h>
#include "replica.h"
#include "migration.h"
#include "arrivals.h"
#include "glide.h"
#include "touchdown.h"
#include "settle.h"

typedef struct {
    Migration before,after;
    FlightHistory trail;
    FieldSample p;
    uint32_t epoch,hp,action;
    double now;
    float pos[3];
    bool seen,owner;
} Input;

static bool allowed(const Input *c){
    return settle_step(&c->before,&c->after,&c->trail,c->epoch,c->p,c->now,
                       c->action,c->pos,c->hp,c->seen,c->owner);
}

static void reject(const char *label,Input c){
    if(allowed(&c)){
        fprintf(stderr,"Unexpected approval for %s\n",label);
        assert(false);
    }
    printf("reject %s\n",label);
}

static void accept(const char *label,Input c){
    assert(allowed(&c));
    printf("accept %s\n",label);
}

static void retarget(Input *c,const float start[3],const float end[3]){
    for(unsigned j=0;j<3;j++){
        c->before.ground.pos[j]=c->after.ground.pos[j]=start[j];
        c->before.last.pos[j]=c->pos[j]=c->p.pos[j]=end[j];
    }
    c->pos[0]+=150.f;
    c->after.last=c->p;
    c->trail.path[c->p.serial%FLIGHT_SAMPLES]=c->p;
    c->trail.path[c->before.last.serial%FLIGHT_SAMPLES]=c->before.last;
}

static void controls(Input valid){
    Input c=valid;
    c.owner=false;reject("no_owner",c);
    c=valid;c.seen=false;reject("no_path",c);
    c=valid;c.action=2050;reject("wrong_action",c);
    c=valid;c.hp--;reject("different_hp",c);
    c=valid;c.epoch++;reject("different_epoch",c);
    c=valid;c.now=c.p.time+.051;reject("stale",c);
    c=valid;c.now=c.p.time-.001;reject("future",c);
    c=valid;c.before.settling=c.after.settling=c.now-.121;reject("timeout",c);
    c=valid;c.trail.path[c.p.serial%FLIGHT_SAMPLES]=(FieldSample){0};reject("no_current_tip",c);
    c=valid;c.trail.path[c.before.last.serial%FLIGHT_SAMPLES]=(FieldSample){0};reject("no_previous_tip",c);
    c=valid;c.pos[0]=c.p.pos[0]+32.f;c.pos[2]=c.p.pos[2];reject("rest_at_32",c);
    c.pos[0]+=.5f;accept("above_32",c);
    c.pos[0]=c.p.pos[0]+450.f;c.pos[1]=c.p.pos[1]+100.f;accept("limits_450_100",c);
    c.pos[0]+=.5f;reject("remote",c);
    c=valid;c.pos[1]=c.p.pos[1]+101.f;reject("wrong_height",c);
    c=valid;c.before.high=2;reject("too_few_high_samples",c);
    c=valid;c.before.stable=3;c.after.stable=4;reject("fourth_ground_reading",c);
    c=valid;c.after.stable=1;reject("no_new_ground_reading",c);
    c=valid;c.after.landed=c.now;reject("already_confirmed",c);
    c=valid;c.after.last.pos[1]+=1.f;reject("different_after_pose",c);
    c=valid;c.trail.path[c.p.serial%FLIGHT_SAMPLES].time-=.001;reject("changed_tip_clock",c);
    c=valid;c.trail.path[c.before.last.serial%FLIGHT_SAMPLES].id++;reject("unrelated_prior",c);
    c=valid;c.before.last.pos[1]+=36.f;
    c.trail.path[c.before.last.serial%FLIGHT_SAMPLES]=c.before.last;reject("vertical_motion",c);
    c=valid;c.before.last.pos[0]+=135.f;
    c.trail.path[c.before.last.serial%FLIGHT_SAMPLES]=c.before.last;reject("fast_owner",c);
    c=valid;c.before.last.time=c.p.time-.086;
    c.trail.path[c.before.last.serial%FLIGHT_SAMPLES]=c.before.last;reject("long_step",c);
    c=valid;c.before.last.serial=c.p.serial-3;
    c.trail.path[c.before.last.serial%FLIGHT_SAMPLES]=c.before.last;reject("missed_publications",c);
    c=valid;c.before.ground.pos[0]=c.after.ground.pos[0]=15131.f;
    c.before.ground.pos[1]=c.after.ground.pos[1]=-113.f;
    c.before.ground.pos[2]=c.after.ground.pos[2]=-2179.f;reject("parallel_origin",c);
    c=valid;c.p.pos[0]-=400.f;c.before.last.pos[0]-=400.f;c.pos[0]-=400.f;
    c.after.last=c.p;c.trail.path[c.p.serial%FLIGHT_SAMPLES]=c.p;
    c.trail.path[c.before.last.serial%FLIGHT_SAMPLES]=c.before.last;reject("off_gate",c);
    c=valid;c.before=c.after;c.now+=.003;
    assert(field_travel(&c.after,c.p,c.now,c.action,c.pos,true,true)==TRAVEL_NONE);
    assert(c.after.stable==2);reject("repeat",c);
    /* Synthetic matched gates exercise both steeper southern paths independently
       of native playback. Measured trajectories are replayed without mutation. */
    const float boundary[3]={14980.f,-71.f,-3386.f},west[3]={7476.f,-50.f,-531.f};
    const float parallel[3]={15131.f,-113.f,-2179.f},east[3]={7558.f,-82.f,61.f};
    const float old[3]={12750.f,-45.f,-3350.f},unknown[3]={0.f,0.f,0.f};
    c=valid;retarget(&c,boundary,west);accept("boundary",c);
    c.before.last.pos[0]+=65.f;c.trail.path[c.before.last.serial%FLIGHT_SAMPLES]=c.before.last;
    accept("owner_step_65",c);
    c.before.last.pos[0]+=.5f;c.trail.path[c.before.last.serial%FLIGHT_SAMPLES]=c.before.last;
    reject("owner_step_over_65",c);
    c=valid;retarget(&c,parallel,east);accept("parallel",c);
    retarget(&c,boundary,east);reject("boundary_to_parallel",c);
    retarget(&c,parallel,west);reject("parallel_to_boundary",c);
    retarget(&c,unknown,old);reject("unrecognized_5_to_2_launch",c);
}

static void middle_controls(Input valid){
    assert(valid.p.serial-valid.before.last.serial==2 && allowed(&valid));
    const unsigned mid=(valid.p.serial-1)%FLIGHT_SAMPLES;
    Input c=valid;
    c.trail.path[mid]=(FieldSample){0};reject("missing_middle",c);
    c=valid;c.trail.path[mid].time=c.p.time;reject("unordered_middle",c);
    c=valid;c.trail.path[mid].health--;reject("different_middle_hp",c);
    c=valid;c.trail.path[mid].pos[0]+=130.f;reject("middle_excursion",c);
}

int main(void){
    (void)follow_sample;(void)pose_current;(void)hop_origin;(void)flight_repeat;(void)flight_seen;
    unsigned epoch,drop,hp,publications;
    while(scanf("%u %u %u %u",&epoch,&drop,&hp,&publications)==4){
        Migration trip={0},baseline={0};
        FlightHistory path={0};
        for(unsigned i=0;i<publications;i++){
            FieldSample p={.health=hp,.id=7};
            unsigned n;
            assert(scanf("%u %lf %f %f %f %u",&p.serial,&p.time,p.pos,p.pos+1,p.pos+2,&n)==6);
            flight_note(&path,epoch,11,12,p,GU_TRAVEL);
            for(unsigned j=0;j<n;j++){
                unsigned seen,match,owner;
                Input c={.before=trip,.p=p,.epoch=epoch,.hp=hp,.action=GU_TRAVEL,.trail=path};
                assert(scanf("%lf %u %u %u %f %f %f",&c.now,&seen,&match,&owner,
                             c.pos,c.pos+1,c.pos+2)==7);
                c.seen=seen;c.owner=owner;
                int move=field_travel(&trip,p,c.now,GU_TRAVEL,c.pos,true,match);
                int plain=field_travel(&baseline,p,c.now,GU_TRAVEL,c.pos,true,match);
                c.after=trip;
                bool first=move==TRAVEL_NONE && first_contact(&c.before,&trip,&path,epoch,p,
                                  c.now,GU_TRAVEL,c.pos,hp,seen,owner);
                bool adjust=move==TRAVEL_NONE && allowed(&c);
                assert(!adjust || (!first && trip.airborne && !trip.landed && trip.settling &&
                       trip.stable>1 && trip.stable<=3 && trip.last.serial>c.before.last.serial));
                if(drop==7714 && p.serial==7715){assert(adjust);controls(c);}
                if(drop==7608 && p.serial==7610 && !j)middle_controls(c);
                if(drop==4938 && p.serial==4939 && !j){
                    Input valley=c;
                    valley.pos[1]=p.pos[1];valley.pos[0]=p.pos[0]+150.f;valley.pos[2]=p.pos[2];
                    reject("valley_even_at_ground_height",valley);
                }
                assert(move==plain && trip.landed==baseline.landed && trip.stable==baseline.stable &&
                       trip.settling==baseline.settling && trip.last.serial==baseline.last.serial);
                printf("%u %u %u %d %u %u %u %u\n",drop,p.serial,j,move,trip.stable,
                       (unsigned)first,(unsigned)adjust,c.before.last.serial);
            }
        }
    }
    return ferror(stdin);
}
'''


def _fixture(label,start,drop,end):
    folder = BASE/label
    host,guest = [read_draws(folder/(n+'.txt')) for n in ('HunterA','HunterB')]
    times = [g.now for g in guest]
    path = [h for h in host if start <= h.serial <= end]
    assert [h.serial for h in path] == list(range(start,end+1))
    assert len({h.epoch for h in path}) == len({h.hp for h in path}) == 1
    check, = [c for c in _events(folder/'HunterB.txt')[0] if c['serial']==drop]
    assert math.dist(check['target'],path[drop-start].actor)<.03
    callbacks = {h.serial:[] for h in path}
    with (folder/'HunterB.txt').open(errors='replace') as stream:
        for line in stream:
            if '[glide-flight]' not in line:
                continue
            w = line.split()
            k = int(w[2])
            if k not in callbacks:
                continue
            h = path[k-start]
            first = k==drop and not callbacks[k]
            age = check['age_ms']/1000 if first else float(w[4])
            now = h.published+age
            g = guest[bisect_left(times,now)]
            assert g.hp == h.hp and 0<=g.now-now<.15
            pos = check['native'] if first else list(g.actor)
            callbacks[k].append(dict(serial=k,now=now,seen=bool(int(w[6])),match=bool(int(w[8])),
                owner=check['owner'] if first else True,owner_observed=first,age_ms=round(age*1000,3),
                logged_move=int(w[12]),repeat=bool(int(w[10])),host=list(h.actor),guest=pos,
                guest_frame=g.frame if not first else None,draw_skew_ms=round(1000*(g.now-now),3)
                if not first else None,dxz=round(math.dist(pos[::2],h.actor[::2]),3),
                dy=round(pos[1]-h.actor[1],3)))
    assert callbacks[start] and callbacks[end][-1]['logged_move']==2
    rows = [[path[0].epoch,drop,path[0].hp,len(path)]]
    for h in path:
        calls = callbacks[h.serial]
        rows.append([h.serial,h.published,*h.actor,len(calls)])
        for c in calls:
            rows.append([c['now'],int(c['seen']),int(c['match']),int(c['owner']),*c['guest']])
    return rows,callbacks,check


def _run(rows):
    text = ''.join(' '.join(map(str,r))+'\n' for r in rows)
    env = os.environ.copy()
    env.setdefault('ZIG_GLOBAL_CACHE_DIR',str(ROOT.parent/'zig-global-cache'))
    env.setdefault('ZIG_LOCAL_CACHE_DIR',str(ROOT.parent/'zig-local-cache'))
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        src,exe = Path(tmp)/'settle.c',Path(tmp)/'settle.exe'
        src.write_text(HARNESS)
        subprocess.run([str(ROOT.parent/'windows-tools/ziglang/zig.exe'),'cc','-std=c11','-O0',
            '-UNDEBUG','-Wall','-Wextra','-Werror','-I',str(HERE),str(src),'-o',str(exe)],
            cwd=ROOT,env=env,check=True)
        out = subprocess.run([str(exe)],input=text,text=True,stdout=subprocess.PIPE,check=True)
    return out.stdout.splitlines()


def replay():
    """Return JSON-compatible decisions. Preserve the recorded inputs after each decision."""
    if not __debug__:
        raise RuntimeError('Settling replay requires assertions')
    data,fixtures = [],{}
    for label,start,drop,end,_,_ in FLIGHTS:
        rows,callbacks,check = _fixture(label,start,drop,end)
        data.extend(rows)
        fixtures[drop] = callbacks,check
    controls,accepted = [],[]
    for line in _run(data):
        if line.startswith('accept '):
            accepted.append(line.split()[1])
            continue
        if line.startswith('reject '):
            controls.append(line.split()[1])
            continue
        drop,k,j,move,stable,first,adjust,previous = map(int,line.split())
        r = fixtures[drop][0][k][j]
        assert move == (0 if r['repeat'] else r['logged_move']), (drop,k,j,move,r)
        r.update(move=move,stable=stable,first_contact=bool(first),adjust=bool(adjust),previous=previous)
    assert len(set(controls)) == len(controls) == 36
    assert set(accepted) == {'above_32','limits_450_100','boundary','parallel','owner_step_65'}
    flights = []
    for label,start,drop,end,variant,expected in FLIGHTS:
        callbacks,check = fixtures[drop]
        calls = [c for group in callbacks.values() for c in group]
        steps = [c for c in calls if c['serial']>=drop]
        approved = [c['serial'] for c in calls if c['adjust']]
        assert approved==expected, (label,drop,approved,steps)
        assert [c['serial'] for c in calls if c['move']==2] == [end]
        assert [c['serial'] for c in calls if c['first_contact']] == ([drop] if check['contact'] else [])
        assert steps[0]['stable']==1 and steps[0]['previous']==check['previous']
        elapsed = round(1000*(steps[-1]['now']-steps[0]['now']),3)
        assert elapsed >= 64.9 and len({s['serial'] for s in steps})>=3
        if drop==7714:
            assert steps[1]['guest_frame']==15316 and steps[1]['stable']==2
        flights.append(dict(capture=label,variant=variant,start=start,drop=drop,landing=end,
            callbacks=len(calls),approved=approved,confirmation_ms=elapsed,steps=steps))
    return dict(scope='Retrospective policy decisions only. Owner positions and publication times come '
        'from native draws. Guest callbacks use glide-flight ages, seen and match flags. The first ground '
        'check uses logged pre-write native XYZ and owner status agreement. Other guest positions use the '
        'next native draw, which can include an earlier correction. Prior identity match, substitute IDs, '
        'continuous travel action and unlogged owner status agreement are assumed. Each decision is tested '
        'against unchanged recorded inputs. No projected post-write trajectory or rendering is inferred.',
        policy=_sha(HERE/'settle.h'),test=_sha(Path(__file__)),negative_tests=controls,
        synthetic_approvals=accepted,flights=flights)


if __name__ == '__main__':
    print(json.dumps(replay(),indent=2,allow_nan=False))
