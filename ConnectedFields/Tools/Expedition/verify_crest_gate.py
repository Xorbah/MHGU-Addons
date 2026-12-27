"""Recorded Summit missed-callback replay and conditional valley trajectory replay."""
from bisect import bisect_left
import csv
import json
import math
import os
from pathlib import Path
import subprocess
import tempfile
from crest_gate import HERE, integrate, arrivals
from verify_arrivals import ROOT, _sha
from glide_draws import read_draws

LIVE=HERE.parents[1]/'Review/Expedition/Summit/Live'


def replay(folder=LIVE,combat=None):
    if not __debug__:raise RuntimeError('Assertions required')
    folder=Path(folder)
    if combat is None:combat=(ROOT/'summit-release/hud_src/combat.h').read_text()
    assembled=integrate(combat)
    assert 'FieldSample prior_lift=trail.path[(p.serial-1)%FLIGHT_SAMPLES]' in assembled
    gate=arrivals()
    policy=(HERE/'crest_gate.h').read_text().strip()
    ascent=(HERE/'ascent.h').read_text().strip()
    suffix=ascent[ascent.index('static bool retry_flight('):]
    assert assembled.count(gate)==assembled.count(policy)==1
    selected=assembled[assembled.index(policy):assembled.index(suffix)+len(suffix)]
    host={x.serial:x for x in read_draws(folder/'HunterA.txt')}
    guest=read_draws(folder/'HunterB.txt')
    times=[g.now for g in guest]
    calls={};checks={};hops={};markers={}
    for line in (folder/'HunterB.txt').read_text(errors='replace').splitlines():
        if '[glide-flight]' in line:
            w=line.split()
            calls.setdefault(int(w[2]),[]).append((float(w[4]),int(w[6]),int(w[8])))
        elif '[replica-check]' in line:
            w=line.split();checks[int(w[2])]=w
        elif '[hop-check]' in line:
            w=line.split();hops[int(w[2])]=w
        elif '[field-track] used ' in line:
            w=line.split();markers[int(w[3])]=w
    assert 6297 not in calls and calls[6298][0][1:]==(1,1) and len(calls[6298])==2
    assert not any(k in calls for k in range(6633,6727))
    fresh=[k for k in sorted(checks) if 6621<=k<=6651 and 'agree' in checks[k] and
           checks[k][10]==checks[k][12]=='1' and checks[k][16]==checks[k][18]=='1206']
    assert 6633 in fresh and 6651 in fresh
    assert math.dist(host[6295].actor,list(map(float,markers[2344][7:10])))<1
    assert math.dist(host[6651].actor,list(map(float,markers[2475][7:10])))<1
    with (folder/'actions.csv').open() as stream:
        actions={int(r['host_frame']):int(r['host_act']) for r in csv.DictReader(stream)}
    assert actions[25001]==15362 and actions[25003]==25602
    assert host[6634].frame==25003
    for k in (6297,6652):
        assert host[k].actor[::2]==host[k-1].actor[::2]
        assert abs(host[k].actor[1]-host[k-1].actor[1]-339)<.03
    rows=[]
    for code,lo,hi in [(1,6274,6300),(2,6634,6726),(3,6634,6726)]:
        rows.append([code,host[lo].epoch,hi-lo+1])
        for k in range(lo,hi+1):
            x=host[k]
            assert x.epoch==host[lo].epoch and x.hp==1206
            if code==1:callbacks=calls.get(k,[])
            else:
                age=float(hops[k][8]) if k in (6652,6653) else float(checks[k][4]) if k in fresh else .015
                callbacks=[(age,int(k!=lo),1)]
            rows.append([k,x.hp,x.published,*x.actor,len(callbacks)])
            for age,seen,match in callbacks:
                now=x.published+age
                g=guest[bisect_left(times,now)-1]
                pos=g.actor
                if k==6298:
                    assert g.hp==x.hp and g.serial==6296
                    assert abs(math.dist(pos,x.actor)-float(checks[k][6]))<.12
                if k==6652:
                    w=hops[k]
                    assert int(w[4])==25602 and int(w[22])==1 and int(w[24])==int(w[26])==x.hp
                    pos=[x.actor[0]+float(w[20]),float(w[12]),x.actor[2]]
                if k>6652:pos=host[k-1].actor
                rows.append([now,seen,match,*pos])
    env=os.environ.copy()
    env.setdefault('ZIG_GLOBAL_CACHE_DIR',str(ROOT.parent/'zig-global-cache'))
    env.setdefault('ZIG_LOCAL_CACHE_DIR',str(ROOT.parent/'zig-local-cache'))
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        exe=Path(tmp)/'crest.exe'
        (Path(tmp)/'gates.h').write_text(gate)
        (Path(tmp)/'policy.h').write_text(selected)
        subprocess.run([str(ROOT.parent/'windows-tools/ziglang/zig.exe'),'cc','-std=c11','-O0',
            '-UNDEBUG','-Wall','-Wextra','-Werror','-I',str(HERE),'-I',tmp,
            str(HERE/'test_crest_gate.c'),'-o',str(exe)],cwd=ROOT,env=env,check=True)
        text=''.join(' '.join(map(str,row))+'\n' for row in rows)
        lines=subprocess.run([str(exe)],input=text,text=True,check=True,stdout=subprocess.PIPE).stdout.splitlines()
    controls=[l.split()[1] for l in lines if l.startswith('reject ')]
    tests=[list(map(int,l.split()[1:])) for l in lines if l.startswith('pass ')]
    assert len(set(controls))==24 and tests==[[1,2,0],[2,39,0],[3,39,0]],tests
    return dict(scope='Offline only. Real owner samples. First route uses guest callback ages, path '
        'and match flags, the preceding guest draw and substitute IDs. Current owner status agreement '
        'is assumed. Second route uses the observed travel action at 6634 and the recorded native '
        'radius and Y at 6652. Guest callbacks never armed here in Summit. The second replay assumes '
        'one eligible callback per owner sample, 15 ms age when absent, path and owner agreement, '
        'previous owner pose in flight, and a modeled prior landing for case 3. No game writes.',
        source=_sha(HERE/'crest_gate.h'),transform=_sha(HERE/'crest_gate.py'),test=_sha(HERE/'test_crest_gate.c'),
        skipped=dict(previous=6296,missing=6297,trigger=6298,baseline_first_air=6300,
            host_sample_gain_ms=round((host[6300].published-host[6298].published)*1000,3),
            trigger_age_ms=round(calls[6298][0][0]*1000,3),gap=float(checks[6298][6])),
        valley=dict(matched_approach=fresh,origin=host[6634].actor,first_lift=6652,
            baseline_y=float(hops[6652][16]),owner_y=host[6652].actor[1],air_start=6653,
            air_count=39,stopped=6692,confirmed=None,recorded_owner_ground=6724,
            gap_ms=round((host[6692].published-host[6691].published)*1000,3),endpoint=host[6724].actor,
            start_modes=['fresh','previously_landed'],guard_tests=['outside_radius','wrong_height',
            'unmatched','no_agreement','guest_far','off_corridor']),negative_tests=controls)


if __name__=='__main__':
    print(json.dumps(replay(),indent=2,allow_nan=False))
