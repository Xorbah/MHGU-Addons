"""Assemble and replay the first-rise change without editing an installed HUD."""
from bisect import bisect_left
import json
import math
import os
from pathlib import Path
import subprocess
import tempfile

from glide_draws import read_draws
from verify_arrivals import HERE, ROOT, _sha, _sources
from verify_ascent import POOL, _fixture

LIVE=HERE.parents[1]/'Review/Expedition/Tandem/Live'
DUET=LIVE.parents[1]/'Duet/Live'


def integrate(combat: str) -> str:
    """Allow one extra case in the height predicate and leave the caller intact."""
    raw=(HERE/'ascent.h').read_text().strip()
    gate='dy>=335.f && dy<=365.f'
    call='takeoff_step(&approach,&trip,&trail,epoch,p,now,'
    if (combat.count(raw)!=1 or raw.count(gate)!=1 or combat.count(call)!=1 or
            'summit_step(' in combat or combat.count('if(lift)pos[1]=p.pos[1];')!=1):
        raise ValueError('Expected one unmodified ascent policy and vertical takeoff call')
    extra=(HERE/'summit.h').read_text().strip()
    return combat.replace(raw,extra+'\n\n'+raw.replace(gate,
        '(('+gate+') || summit_step(prior,next,trail,p,native))'))


def _departures(folder,edges):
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
                (lifts if w[1]=='[flight-lift]' else hops)[int(w[2])]=w
    data,results=[],[]
    for edge,route,old in edges:
        w=lifts[edge];r=hops[edge]
        start=edge-int(w[6])
        assert start==edge-30 and int(w[12])==old
        epoch=host[start].epoch
        data.append([epoch,edge,edge-start+2,old])
        for k in range(start,edge+2):
            h=host[k]
            assert h.epoch==epoch and h.hp==host[start].hp
            data.append([k,h.hp,h.published,*h.actor,len(calls.get(k,[]))])
            for age,seen,match,repeat,move in calls.get(k,[]):
                now=h.published+age
                g=guest[bisect_left(times,now)]
                assert g.hp==h.hp and 0<=g.now-now<.1
                pos=list(g.actor)
                # Owner evidence is only used by the lift helper, whose
                # instrumented result is available on the actual rise.
                owner=1
                if k in (edge,edge+1):
                    assert g.fresh and g.serial==k and g.epoch==epoch and g.published==h.published
                if k==edge:
                    a=host[k-1]
                    assert len(calls[k])==1 and int(w[4])==a.serial and int(w[8])==seen==match==1
                    assert int(r[4])==25602 and int(r[6])==repeat==move==0 and float(r[8])==age
                    assert float(w[20])==h.actor[1]==float(r[18]) and float(w[18])==g.actor[1]==float(r[16])
                    assert int(r[24])==int(r[26])==g.hp and int(r[22])==1
                    assert a.actor[::2]==h.actor[::2] and source[k]['before']==a.actor[1]
                    assert math.dist(h.actor,source[k]['pos'])<.03 and float(w[14])==float(r[12])
                    owner=int(w[10])
                    radius=float(r[20])
                    scale=radius/math.dist(g.actor[::2],h.actor[::2])
                    pos=[h.actor[j]+(g.actor[j]-h.actor[j])*scale for j in range(3)]
                    pos[1]=float(r[12])
                    results.append(dict(hunt=folder.parent.name,route=route,serial=k,
                        host_frame=h.frame,guest_frame=g.frame,rise=round(h.actor[1]-a.actor[1],3),
                        prior_y=a.actor[1],target_y=h.actor[1],observed_y=g.actor[1],
                        observed_error=round(h.actor[1]-g.actor[1],3),native_xz=radius,native_y=pos[1],
                        owner_agrees=bool(owner),on_path=bool(seen),age_ms=round(age*1000,3),
                        old_approved=bool(old),new_approved=True))
                    first_draw=g.now
                if k==edge+1:
                    assert move==1 and math.dist(h.actor,g.actor)<.03
                    results[-1].update(confirmed=k,confirmation_ms=round(1000*(g.now-first_draw),3))
                data.append([now,seen,match,0 if repeat else move,owner,*pos])
    return data,results


def replay(folder=LIVE,combat=None,*,release=None):
    """Compile the assembled policy and compare it to the prior one on all five departures."""
    if not __debug__:
        raise RuntimeError('Summit replay requires assertions')
    if combat is None:
        combat=(ROOT/'duet-release/hud_src/combat.h').read_text()
    candidate=integrate(combat)
    raw=(HERE/'ascent.h').read_text().strip()
    extra=(HERE/'summit.h').read_text().strip()
    retry=raw[raw.index('static bool retry_flight('):]
    policy=candidate[candidate.index(extra):candidate.index(retry)+len(retry)]
    assert candidate.replace(policy,raw)==combat and policy.count('summit_step(')==2
    prev=raw[:raw.index('static bool retry_flight(')].replace('takeoff_step(','previous_step(')
    pool=(HERE/'test_ascent.c').read_text()
    assert pool.count('#include "ascent.h"')==1
    if release is not None:
        # Re-run all earlier fixtures with the exact route and lift blocks
        # present in the final package. Do not change the historical default.
        import ridge_valley
        migration,step,gates=ridge_valley.blocks()
        assert all(release.count(k)==1 for k in (migration,step,gates,retry))
        policy=release[release.index(step):release.index(retry)+len(retry)]
        assert policy.count('summit_step(')==2
        pool=pool.replace('#include "migration.h"',migration)
        pool=pool.replace('#include "arrivals.h"',gates)
    pool=pool.replace('#include "ascent.h"',prev+'\n'+policy)
    data,results=_departures(Path(folder),[(5747,'5->2',0),(7577,'2->1 parallel',0)])
    extra_data,old=_departures(DUET,[(10247,'5->2',1)])
    pool_data,previous,retry_case=_fixture(POOL)
    env=os.environ.copy()
    env.setdefault('ZIG_GLOBAL_CACHE_DIR',str(ROOT.parent/'zig-global-cache'))
    env.setdefault('ZIG_LOCAL_CACHE_DIR',str(ROOT.parent/'zig-local-cache'))
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        (Path(tmp)/'pool.h').write_text(pool)
        exe=Path(tmp)/'summit.exe'
        subprocess.run([str(ROOT.parent/'windows-tools/ziglang/zig.exe'),'cc','-std=c11','-O0',
            '-UNDEBUG','-Wall','-Wextra','-Werror','-I',str(HERE),'-I',tmp,
            str(HERE/'test_summit.c'),'-o',str(exe)],cwd=ROOT,env=env,check=True)
        def run(rows,*args):
            text=''.join(' '.join(map(str,row))+'\n' for row in rows)
            return subprocess.run([str(exe),*args],input=text,text=True,
                                  stdout=subprocess.PIPE,check=True).stdout.splitlines()
        lines=run(data+extra_data)+run(pool_data,'pool')
    controls={};approved=[];retry_tests=[]
    for line in lines:
        w=line.split()
        if w[0]=='lift':
            assert int(w[3])==int(w[2])+1
            approved.append(int(w[1]))
        elif w[0]=='reject':
            controls.setdefault(int(w[1]),[]).append(w[2])
        else:
            assert w[0]=='retry_reject'
            retry_tests.append(w[1])
    assert approved==[5747,7577,10247,6574,8602]
    assert controls[5747]==controls[7577] and len(set(controls[5747]))==40
    assert controls[10247]==controls[6574]==controls[8602]==controls[5747][:21]
    assert len(set(retry_tests))==12
    return dict(scope='Offline decisions only. The two new launches and prior Duet lift use measured '
        'owner agreement. Pool assumes owner agreement. All use the logged native Y and XZ radius '
        'along the drawn direction at takeoff. Other callbacks use the next guest draw. Identity '
        'matching, placeholder actor IDs and continuous travel are assumed. The Pool retry is modeled. '
        'The old yaw, XZ, HP, second-rise requirement and retry policy are unchanged.',
        source=_sha(HERE/'summit.h'),prior_source=_sha(HERE/'ascent.h'),test=_sha(HERE/'test_summit.c'),
        new=results,duet=old,pool=previous,approved=approved,negative_tests=controls[5747],
        additional_positive_rises=[368.5,374.5],pool_retry=retry_case,retry_negative_tests=retry_tests)


if __name__=='__main__':
    print(json.dumps(replay(),indent=2,allow_nan=False))
