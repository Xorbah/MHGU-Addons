"""Replay Landing/Second's Area 2 ledge through the isolated ledge policy."""
from copy import deepcopy
import csv
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import tempfile

from drift_metrics import _ms, _delta
from field import ROOT
from glide_draws import nearest, read_draws

HERE = Path(__file__).resolve().parent
CAPTURE = HERE.parents[1]/'Review/Expedition/Landing/Second'

HARNESS = r'''
#include <assert.h>
#include <math.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include "replica.h"
#include "migration.h"
#include "arrivals.h"
#include "ledge.h"

int main(void){
    (void)follow_sample;(void)field_travel;
    unsigned trial,n;
    while(scanf("%u %u",&trial,&n)==2){
        Migration m={0};
        LedgeHold held={0};
        bool done=false;
        for(unsigned i=0;i<n;i++){
            unsigned epoch,serial,id,hp,guest_hp,action,agree,support;
            double tx,now;
            float x,y,z,guest[3];
            assert(scanf("%u %u %u %u %u %lf %lf %u %u %u %f %f %f %f %f %f",
                &epoch,&serial,&id,&hp,&guest_hp,&tx,&now,&action,&agree,&support,
                &x,&y,&z,guest,guest+1,guest+2)==16);
            if(done)continue;
            FieldSample p={.serial=serial,.id=id,.health=hp,.time=tx,.pos={x,y,z}};
            if(i==0){m.ground=p;m.landed=now;continue;}
            if(i==1){m.last=p;m.contact=now;m.departed=true;continue;}
            /* The caller retains the preceding landing during a hold. No
               decision is fed into migration or copied into later inputs. */
            int decision=ledge_step(&held,&m,epoch,p,now,action,guest,guest_hp,agree,support);
            assert(decision==LEDGE_IDLE || decision==LEDGE_WAIT ||
                   decision==LEDGE_RECOVER || decision==LEDGE_REJECT);
            const char *name=decision==LEDGE_IDLE?"idle":decision==LEDGE_WAIT?"wait":
                             decision==LEDGE_RECOVER?"recover":"reject";
            printf("%u %u %s\n",trial,serial,name);
            done=decision!=LEDGE_WAIT;
        }
    }
    return ferror(stdin);
}
'''


def _recording():
    host, guest = [read_draws(CAPTURE/(s+'.txt')) for s in ('HunterA','HunterB')]
    selected = [h for h in host if h.serial == 5513 or 5630 <= h.serial <= 5699]
    assert [h.serial for h in selected] == [5513,*range(5630,5700)]
    assert len({h.epoch for h in selected}) == 1 and selected[0].epoch
    actions = {}
    with (CAPTURE/'HunterA.txt').open(errors='replace') as stream:
        for line in stream:
            if '[hop-source]' in line:
                w = line.split()
                actions[int(w[2])] = int(w[4])
    assert actions[5631] == 2050 and all(actions[k] == 15362 for k in range(5632,5678))
    assert actions[5700] == 0x6402
    with (CAPTURE/'HunterA/actions.csv').open(newline='') as stream:
        by_frame = {int(r['host_frame']):int(r['host_act']) for r in csv.DictReader(stream)}
    checks = {}
    with (CAPTURE/'HunterB.txt').open(errors='replace') as stream:
        for line in stream:
            if '[replica-check]' in line:
                w = line.split()
                if 5631 <= int(w[2]) <= 5699:
                    assert w[9] == 'agree' and w[15] == 'hp' and w[17] == 'owner'
                    checks.setdefault(int(w[2]), []).append((float(w[4]),bool(int(w[10])),int(w[16]),int(w[18])))
            elif '[glide-flight] 5513 ' in line:
                w = line.split()
                assert int(w[12]) == 2
                landed_age = float(w[4])
            elif '[migration] rewind 5630 action 2050 ' in line:
                rewind = _ms(line)
    times = [g.now for g in guest]
    rows = {}
    for h in selected:
        k = h.serial
        if k == 5513:
            now = h.published+landed_age
        elif k == 5630:
            now = h.now+_delta(rewind,_ms(h.stamp))/1000
        elif k in checks:
            age, _, hp, owner = checks[k][0]
            assert hp == owner == h.hp
            now = h.published+age
        else:
            now = h.now
        g = guest[nearest(times,h.now)]
        assert abs(g.now-h.now) < .05 and g.hp == h.hp
        action = actions.get(k, 2050 if k == 5630 else 0x6402)
        if h.frame in by_frame and k != 5513:
            assert by_frame[h.frame] == action
        rows[k] = dict(epoch=h.epoch, serial=k, id=7, hp=h.hp, guest_hp=g.hp, tx=h.published,
            now=now, action=action, agree=checks[k][0][1] if k in checks else False,
            support=True, host=list(h.actor), guest=list(g.actor), host_frame=h.frame,
            guest_frame=g.frame, guest_skew_ms=round((g.now-h.now)*1000,3))
    assert set(range(5631,5700))-checks.keys() == {5671,5693}
    assert by_frame[rows[5677]['host_frame']] == 15362 and by_frame[rows[5679]['host_frame']] == 0x6402
    return rows, [k for k in rows if k<=5630 or k in checks]


def _cases(rows, observed):
    cases = {}
    def case(name):
        r = deepcopy(rows)
        cases[name] = [r[k] for k in observed]
        return r
    case('recorded')
    delayed = case('later_first_action')
    for k in range(5632,5635):
        delayed[k]['action'] = 2050
    case('travel_one_later')[5678]['action'] = 15362
    cases['unconfirmed_missing_callbacks'] = list(rows.values())
    case('no_landing')[5513]['now'] = 0.
    case('stale_contact')[5630]['now'] -= .25
    case('stale_sample')[5632]['now'] = rows[5632]['tx']+.1
    case('changed_id')[5632]['id'] += 1
    case('changed_epoch')[5632]['epoch'] += 1
    case('changed_hp')[5632]['hp'] -= 1
    case('wrong_deck')[5632]['host'][1] = 100.
    case('wrong_guest')[5633]['guest'] = [0.,-318.,2358.]
    case('broken_serial')[5632]['serial'] += 4
    case('bad_action')[5632]['action'] = 0
    case('already_here')[5680]['guest'] = rows[5680]['host']
    r = case('long_publication_gap')
    r[5677]['tx'] += .010
    r[5677]['now'] += .010
    # Three distinct corroborated samples in under 65 ms are insufficient.
    r = case('short_plateau')
    r[5680]['tx'] = r[5678]['tx'] + .060
    r[5680]['now'] = r[5680]['tx'] + .010
    cases['short_plateau'] = cases['short_plateau'][:observed.index(5680)+1]
    for key in ('support','agree'):
        r = case('without_'+key)
        for k in range(5678,5700):
            r[k][key] = False
    r = case('no_travel')
    for k in range(5678,5700):
        r[k]['action'] = 15362
    # Identical serial and publication time must not earn another stable step.
    r = case('duplicate')
    copy = deepcopy(r[5679])
    copy['now'] += .010
    cases['duplicate'].insert(observed.index(5679)+1,copy)
    # Keep the captured lower deck point corroborated so only the overall
    # elapsed-time limit expires, not the sampling gap or the marker timer.
    timeout = [rows[k] for k in (5513,5630,5631)]
    for i in range(100):
        p = deepcopy(rows[5632])
        p.update(serial=5632+i,tx=p['tx']+i/30,now=p['now']+i/30,agree=True)
        timeout.append(p)
    cases['timeout'] = timeout
    return cases


def _run(cases):
    data = []
    for i, trial in enumerate(cases.values()):
        data.append(f'{i} {len(trial)}')
        for r in trial:
            data.append(' '.join(map(str,[r['epoch'],r['serial'],r['id'],r['hp'],r['guest_hp'],
                r['tx'],r['now'],r['action'],int(r['agree']),int(r['support']),*r['host'],*r['guest']])))
    env = os.environ.copy()
    env.setdefault('ZIG_GLOBAL_CACHE_DIR',str(ROOT.parent/'zig-global-cache'))
    env.setdefault('ZIG_LOCAL_CACHE_DIR',str(ROOT.parent/'zig-local-cache'))
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        src,exe = Path(tmp)/'ledge.c',Path(tmp)/'ledge.exe'
        src.write_text(HARNESS)
        subprocess.run([str(ROOT.parent/'windows-tools/ziglang/zig.exe'),'cc','-std=c11','-O0',
            '-UNDEBUG','-Wall','-Wextra','-Werror','-I',str(HERE),str(src),'-o',str(exe)],
            env=env,cwd=ROOT,check=True)
        out = subprocess.run([str(exe)],input='\n'.join(data)+'\n',text=True,
                             stdout=subprocess.PIPE,check=True).stdout
    answers = {key:[] for key in cases}
    for line in out.splitlines():
        idx,serial,decision = line.split()
        name = list(cases)[int(idx)]
        assert int(serial) == cases[name][2+len(answers[name])]['serial']
        answers[name].append((int(serial),decision))
    return answers


def replay():
    """Return JSON-compatible offline policy decisions with no game writes."""
    if not __debug__:
        raise RuntimeError('Ledge replay requires Python assertions')
    rows, observed = _recording()
    cases = _cases(rows,observed)
    answers = _run(cases)
    positives = ('recorded','later_first_action','travel_one_later','unconfirmed_missing_callbacks','duplicate')
    exceptions = {'no_landing':(5631,'idle'), 'already_here':(5680,'idle'),
                  'short_plateau':(5680,'wait'), 'without_support':(5699,'wait'),
                  'no_travel':(5699,'wait')}
    for name,steps in answers.items():
        assert steps
        serial,decision = steps[-1]
        if name in positives:
            assert steps[0] == (5631,'wait') and decision == 'recover', (name,steps[-1])
            expected = 5681 if name=='travel_one_later' else 5680
            assert all(d=='wait' for _,d in steps[:-1]) and serial == expected, (name,serial)
            upper = [k for k,d in steps if k >= (5679 if name=='travel_one_later' else 5678)]
            assert len(set(upper)) >= 3 and rows[serial]['tx']-rows[upper[0]]['tx'] >= .065
        elif name in exceptions:
            assert steps[-1] == exceptions[name], (name,steps[-1])
        else:
            assert decision == 'reject', (name,steps[-1])
    timeout = cases['timeout']
    index = len(answers['timeout']) + 1
    assert timeout[index-1]['now']-timeout[2]['now'] <= 2.6 < timeout[index]['now']-timeout[2]['now']
    end = answers['recorded'][-1][0]
    def elapsed(a,b):
        return round(1000*(rows[b]['tx']-rows[a]['tx']),3)
    return dict(scope='Landing/Second. Host XYZ and publication clocks from glide draws, nearest native '
        'guest draw and first recorded replica-check age and agreement per observed serial. Identity uses '
        'a substitute ID. Owner status agreement is assumed. Rewind contact time is reconstructed from '
        'the local log clock. The travel action begins at 5678 between observed 5677 and 5679 actions. '
        'The primary replay omits missing callbacks. Each run stops at its first non-wait decision. '
        'Recovery is permission to use the current host XYZ only. Subsequent play is not simulated.',
        policy=hashlib.sha256((HERE/'ledge.h').read_bytes()).hexdigest(),
        test=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        first_wait=5631, recovery_serial=end, wait_count=len(answers['recorded'])-1,
        stable_updates=end-5678+1, stable_ms=elapsed(5678,end),
        hold_ms=round(1000*(rows[end]['now']-rows[5631]['now']),3),
        publication_span_ms=elapsed(5631,end), missing_callbacks=sorted(set(rows)-set(observed)),
        gap_5676_to_5677_ms=elapsed(5676,5677), ground=rows[5513], previous=rows[5630],
        recovery=rows[end], gap_at_recovery=round(math.dist(rows[end]['host'],rows[end]['guest']),3),
        samples=[rows[k] for k in observed if 5631<=k<=end],
        cases={k:dict(serial=v[-1][0],decision=v[-1][1]) for k,v in answers.items()},
        negative_tests=[k for k in answers if k not in positives])


if __name__ == '__main__':
    print(json.dumps(replay(),indent=2,allow_nan=False))
