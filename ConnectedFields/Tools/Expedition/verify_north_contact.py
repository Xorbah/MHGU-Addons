"""Replay the northern Area 2 departure and the recorded Sixth guest checks."""
import csv
import json
import math
import os
from pathlib import Path
import subprocess
import tempfile

from drift_metrics import _delta, _ms
from glide_draws import nearest, read_draws
from verify_arrivals import HERE, ROOT, _sha, _sources

CAPTURE = HERE.parents[1]/'Review/Expedition/Landing/Sixth'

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

int main(void){
    (void)follow_sample;(void)pose_current;(void)hop_origin;(void)flight_repeat;
    Migration trip={0},plain={0};
    FlightHistory path={0};
    unsigned epoch,serial,hp,checked,agree;
    float x,y,z,guest[3],point[3];
    double published,now,age;
    while(scanf("%u %u %u %lf %f %f %f %u",&epoch,&serial,&hp,&published,&x,&y,&z,&checked)==8){
        FieldSample p={.serial=serial,.health=hp,.id=7,.time=published,.pos={x,y,z}};
        flight_note(&path,epoch,11,12,p,GU_TRAVEL);
        if(!checked)continue;
        assert(scanf("%lf %u %f %f %f %lf %f %f %f",&now,&agree,guest,guest+1,guest+2,
                     &age,point,point+1,point+2)==9);
        bool seen=flight_seen(&path,epoch,p,now,now-age,point);
        Migration before=trip;
        int move=field_travel(&trip,p,now,GU_TRAVEL,guest,true,agree||seen);
        int baseline=field_travel(&plain,p,now,GU_TRAVEL,guest,true,agree||seen);
        bool contact=first_contact(&before,&trip,&path,epoch,p,now,GU_TRAVEL,guest,hp,seen,true);
        assert(move==baseline && plain.landed==trip.landed && plain.stable==trip.stable &&
               plain.settling==trip.settling && plain.last.serial==trip.last.serial);
        printf("%u %u %u %d %u %u\n",serial,(unsigned)seen,(unsigned)contact,move,
               trip.stable,before.last.serial);
        if(!contact)continue;
        assert(area_two_launch(before.ground.pos)==ROUTE_NORTH && !before.settling &&
               before.airborne && before.high>=3 && trip.settling==now &&
               trip.stable==1 && !trip.landed && move==TRAVEL_NONE);
        assert(seen && !agree);
        assert(!flight_seen(&path,epoch,p,now,now-.166,point));
        float off[3]={point[0]+5.f,point[1],point[2]};
        assert(!flight_seen(&path,epoch,p,now,now-age,off));
        #define CHECK(b,a,h,t,act,g,hp0,seen0,owner) \
            first_contact(&(b),&(a),&(h),epoch,p,t,act,g,hp0,seen0,owner)
        assert(!CHECK(before,trip,path,now,GU_TRAVEL,guest,hp,false,true));
        assert(!CHECK(before,trip,path,now,GU_TRAVEL,guest,hp,true,false));
        assert(!CHECK(before,trip,path,now,GU_TRAVEL,guest,hp-1,true,true));
        assert(!CHECK(before,trip,path,now,2050,guest,hp,true,true));
        assert(!CHECK(before,trip,path,now,GU_TRAVEL,p.pos,hp,true,true));
        Migration late=trip;
        late.settling=p.time+.051;
        assert(!CHECK(before,late,path,late.settling,GU_TRAVEL,guest,hp,true,true));
        for(unsigned back=1;back<=2;back++){
            FlightHistory missing=path;
            missing.path[(serial-back)%FLIGHT_SAMPLES]=(FieldSample){0};
            assert(!CHECK(before,trip,missing,now,GU_TRAVEL,guest,hp,true,true));
        }
        float swapped[][3]={{14980,-71,-3386},{15131,-113,-2179},{13030,-46,-3142}};
        for(unsigned j=0;j<3;j++){
            Migration wrong=before;
            for(int k=0;k<3;k++)wrong.ground.pos[k]=swapped[j][k];
            assert(!CHECK(wrong,trip,path,now,GU_TRAVEL,guest,hp,true,true));
        }
        Migration duplicate=trip;
        assert(field_travel(&duplicate,p,now+.003,GU_TRAVEL,guest,true,true)==TRAVEL_NONE);
        assert(duplicate.stable==1 && duplicate.settling==now);
        assert(!CHECK(trip,duplicate,path,now+.003,GU_TRAVEL,guest,hp,true,true));
    }
    return ferror(stdin);
}
'''


def _fixture():
    host, guest = [read_draws(CAPTURE/(n+'.txt')) for n in ('HunterA','HunterB')]
    source = _sources(CAPTURE)
    with (CAPTURE/'HunterA/actions.csv').open(newline='') as stream:
        action = {int(r['host_frame']):int(r['host_act']) for r in csv.DictReader(stream)}
    path = [h for h in host if 8866 <= h.serial <= 8932]
    assert [h.serial for h in path] == list(range(8866,8933))
    assert len({h.epoch for h in path}) == 1 and path[0].epoch
    assert all(h.hp == 1240 for h in path) and action[path[0].frame] == 0x6402
    assert all(action[h.frame] == 0x6402 for h in path if h.frame in action)
    for h in path:
        if h.serial in source:
            assert math.dist(h.actor,source[h.serial]['pos']) < .03
    drop = path[-3]
    assert drop.serial == 8930 and drop.actor == (8053.94,-96.92,-1334.80)
    assert source[8930]['before'] == path[-4].actor[1] and source[8930]['hp'] == drop.hp
    times = [g.now for g in guest]
    markers = {g.seq:g.packet for g in guest if 3166 <= g.seq <= 3190}
    callbacks = {}
    with (CAPTURE/'HunterB.txt').open(errors='replace') as stream:
        for line in stream:
            if '[field-track] used ' in line:
                w = line.split()
                seq, stamp = int(w[3]), w[0]
                if seq in markers:
                    assert int(w[5]) == drop.hp and math.dist(markers[seq],list(map(float,w[7:10]))) <= .9
            elif '[replica-check]' in line:
                w = line.split()
                k = int(w[2])
                if not 8866 <= k <= 8932:
                    continue
                assert k not in callbacks and int(w[16]) == int(w[18]) == drop.hp
                h = path[k-8866]
                now = h.published+float(w[4])
                g = guest[nearest(times,now)]
                assert g.hp == h.hp and abs(g.now-now) < .05
                callbacks[k] = dict(now=now, stamp=w[0], age_ms=round(float(w[4])*1000,3),
                    direct=bool(int(w[10])), logged_gap=float(w[6]), marker=seq, marker_time=stamp,
                    marker_age_ms=_delta(_ms(w[0]),_ms(stamp)), point=list(markers[seq]),
                    guest=list(g.actor), guest_frame=g.frame, guest_now=g.now,
                    draw_skew_ms=round(1000*(g.now-now),3))
    check = callbacks[8930]
    assert check['marker'] == 3189 and check['marker_age_ms'] == 48 and check['age_ms'] == 20.4
    assert tuple(check['point']) == path[-4].actor and check['guest_frame'] == 27852
    assert abs(math.dist(check['guest'],drop.actor)-check['logged_gap']) < .15
    return path,callbacks


def _run(path,callbacks):
    rows = []
    for h in path:
        c = callbacks.get(h.serial)
        row = [h.epoch,h.serial,h.hp,h.published,*h.actor,int(bool(c))]
        if c:
            row.extend([c['now'],int(c['direct']),*c['guest'],c['marker_age_ms']/1000,*c['point']])
        rows.append(' '.join(map(str,row)))
    env = os.environ.copy()
    env.setdefault('ZIG_GLOBAL_CACHE_DIR',str(ROOT.parent/'zig-global-cache'))
    env.setdefault('ZIG_LOCAL_CACHE_DIR',str(ROOT.parent/'zig-local-cache'))
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        src,exe = Path(tmp)/'north.c',Path(tmp)/'north.exe'
        src.write_text(HARNESS)
        subprocess.run([str(ROOT.parent/'windows-tools/ziglang/zig.exe'),'cc','-std=c11','-O0',
            '-UNDEBUG','-Wall','-Wextra','-Werror','-I',str(HERE),str(src),'-o',str(exe)],
            env=env,cwd=ROOT,check=True)
        out = subprocess.run([str(exe)],input='\n'.join(rows)+'\n',text=True,
                             stdout=subprocess.PIPE,check=True).stdout
    result = {}
    for line in out.splitlines():
        k,seen,contact,move,stable,previous = map(int,line.split())
        result[k] = dict(seen=bool(seen),contact=bool(contact),move=move,stable=stable,previous=previous)
    assert list(result) == list(callbacks)
    return result


def replay():
    """Check eligibility only. No game or installation writes are performed."""
    if not __debug__:
        raise RuntimeError('North replay requires Python assertions')
    path,callbacks = _fixture()
    result = _run(path,callbacks)
    assert [k for k,r in result.items() if r['contact']] == [8930], result
    assert [k for k,r in result.items() if r['move']==2] == [8932]
    assert [result[k]['stable'] for k in (8930,8931,8932)] == [1,2,0]
    assert result[8930]['seen'] and not callbacks[8930]['direct']
    elapsed = round(1000*(callbacks[8932]['now']-callbacks[8930]['now']),3)
    air = [k for k,r in result.items() if r['move']==1]
    assert len(air)>=3 and elapsed>=65
    return dict(scope='Offline policy replay of Landing/Sixth using continuous owner publication history '
        'and only logged guest replica checks. The nearest guest draw approximates the callback pose. '
        'Marker age is the difference of millisecond receipt and check log times. The travel action is '
        'interpolated between control reads and verified against available hop-source events. Prior '
        'identity matching and owner status agreement are assumed with substitute IDs. The independent '
        'owner actor agrees with hop-source. No subsequent rendering or game write is simulated.',
        capture=CAPTURE.name,policy=_sha(HERE/'touchdown.h'),arrivals=_sha(HERE/'arrivals.h'),
        test=_sha(Path(__file__)),publications=len(path),callbacks=len(callbacks),first_air=air[0],
        air=len(air),contacts=1,first_contact=8930,landing=8932,landing_confirmation_ms=elapsed,
        stable_updates=3,steps=[dict(serial=h.serial,host=list(h.actor),published=h.published,
            host_frame=h.frame,check=callbacks.get(h.serial),decision=result.get(h.serial))
            for h in path if h.serial in (8866,8868,8889,8890) or h.serial>=8928],
        negative_tests=['expired_marker','unrelated_marker','no_path','no_owner_support','changed_hp',
            'wrong_action','already_grounded','stale_publication','missing_previous_high',
            'missing_second_high','boundary_origin','parallel_origin','valley_origin','duplicate'])


if __name__ == '__main__':
    print(json.dumps(replay(),indent=2,allow_nan=False))
