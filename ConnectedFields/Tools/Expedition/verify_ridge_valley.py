"""Single offline Zig test of both Ridgeway trajectories using the final assembled policy."""
from bisect import bisect_left
import csv
import hashlib
import json
import math
import os
from pathlib import Path
import statistics
import subprocess
import tempfile

import ridge_west
import ridge_valley
import valley_pause
from verify_ridge_west import ROOT,HERE,LIVE,_seconds,fixture as west_fixture


def fixture(folder=LIVE):
    folder=Path(folder)
    host={};guest=[];markers=[];ages={};areas=[];flight_calls=[]
    for i,name in enumerate(('HunterA','HunterB')):
        file=folder/(name+'.txt') if folder!=ROOT else ROOT/f'ridgeway{i}/log.txt'
        with file.open(errors='replace') as stream:
            for line in stream:
                if line<'[14:08:24.':continue
                if line>'[14:08:31.':break
                w=line.split()
                if len(w)<3:continue
                tag=w[1]
                if tag=='[glide]':
                    if i:guest.append((float(w[3]),w))
                    else:host[int(w[5])]=w
                elif not i and tag=='[field]' and 'monster' in w:
                    area=int(w[w.index('monster')+1])
                    if not areas or areas[-1]!=area:areas.append(area)
                elif not i and tag=='[hop-source]' and w[2]=='24702':
                    assert int(w[4])==25602
                    origin=w
                elif i and tag=='[field-track]' and w[2]=='used':
                    markers.append((_seconds(w[0]),int(w[3]),list(map(float,w[7:10])),int(w[5])))
                elif i and tag in ('[replica-check]','[hop-check]'):
                    ages[int(w[2])]=float(w[w.index('age')+1])
                    if tag=='[hop-check]' and w[2]=='24702':edge=w
                elif i and tag=='[glide-flight]':flight_calls.append(int(w[2]))
    assert not flight_calls and areas==[2,1]
    actions=ROOT/'ridgeway0/actions.csv' if folder==ROOT else folder/'actions.csv'
    with actions.open() as stream:
        acts={int(r['host_frame']):int(r['host_act']) for r in csv.DictReader(stream)
              if 32980<=int(r['host_frame'])<=33020}
    assert acts[32982]==15362 and acts[32985]==25602 and int(host[24673][2])==32985
    assert int(edge[4])==25602 and int(edge[24])==int(edge[26])==413
    assert float(origin[8])==float(edge[18])==float(host[24702][11])
    assert float(origin[6])==float(host[24701][11])
    assert host[24702][10:13:2]==host[24701][10:13:2]
    delta=statistics.median(t-_seconds(w[0]) for t,w in guest)
    gt=[t for t,w in guest]
    epoch=int(host[24673][4])
    rows=[[epoch]];path=[];prior=0.
    for k in range(24673,24807):
        h=host[k];tx=float(h[6]);pos=list(map(float,h[10:13]))
        assert int(h[4])==epoch and int(h[7])==413
        now=tx+ages.get(k,.018)
        assert now>prior
        prior=now
        j=bisect_left(gt,now-.00005)
        g=guest[j][1];native=list(map(float,g[10:13]))
        if k==24702:
            assert int(g[5])==k and int(g[9])==1 and float(g[6])==tx
            assert native[1]==float(edge[16])
            native=[pos[0]+float(edge[20]),float(edge[12]),pos[2]]
        t,seq,point,hp=next(r for r in reversed(markers) if r[0]+delta<=now-.001)
        assert hp==413
        rows.append([hp,tx,*pos,now,*native,t+delta,*point])
        path.append(seq)
    peak=(0.,);stale=0;fresh_peak=0.
    for t,g in guest:
        h=min(host.values(),key=lambda u:abs(float(u[3])-t))
        if not 24702<=int(h[5])<=24804:continue
        diff=abs(float(h[3])-t)
        if diff<=.010001:peak=max(peak,(abs(float(h[11])-float(g[11])),int(h[5]),int(g[2]),diff))
        if g[9]=='0':stale+=1
        elif int(g[5]) in host:
            own=host[int(g[5])]
            if own[6]==g[6] and own[4]==g[4] and own[7]==g[7]:
                fresh_peak=max(fresh_peak,abs(float(own[11])-float(g[11])))
    measured_count=sum(k in ages for k in range(24673,24807))
    return rows,dict(areas=areas,approach=24673,first=24702,age_ms=round(1000*ages[24702],3),
        rise=float(edge[10]),native_y=float(edge[12]),native_xz=float(edge[20]),
        observed_y=float(edge[16]),target_y=float(edge[18]),shortfall=round(float(edge[18])-float(edge[16]),3),
        measured_ages=measured_count,modeled_ages=134-measured_count,marker_sequences=[min(path),max(path)],
        marker_at_first_lift=path[24702-24673],marker_at_second_lift=path[24703-24673],
        fresh_peak_y=round(fresh_peak,3),nonfresh_draws=stale,
        timed_peak_y=round(peak[0],3),peak_host=peak[1],peak_guest_frame=peak[2],peak_skew_ms=round(1000*peak[3],3),
        owner_touchdown=24804,owner_xyz=list(map(float,host[24804][10:13])))


def replay(folder=LIVE,combat=None):
    if not __debug__:raise RuntimeError('Assertions required')
    west_rows,_=west_fixture(folder)
    valley_rows,report=fixture(folder)
    if combat is None:combat=(ROOT/'ridgeway-release/hud_src/combat.h').read_text()
    source=ridge_valley.integrate(ridge_west.integrate(valley_pause.integrate(combat)))
    route,rise,gates=ridge_valley.blocks()
    suffix=(HERE/'ascent.h').read_text().strip()
    suffix=suffix[suffix.index('static bool retry_flight('):]
    assert all(source.count(t)==1 for t in (route,rise,gates,suffix))
    ascent=source[source.index(rise):source.index(suffix)+len(suffix)]
    old=(HERE/'migration.h').read_text().strip()
    old=old[old.index('static int migration('):].replace('static int migration(','static int baseline(')
    prelude=(HERE/'test_ascent.c').read_text()
    for key,block in [('migration',route+'\n'+old),('arrivals',gates),('ascent',ascent)]:
        marker=f'#include "{key}.h"'
        assert prelude.count(marker)==1
        prelude=prelude.replace(marker,block)
    west=(HERE/'test_ridge_west.c').read_text()
    assert west.count('int main(')==1
    env=os.environ.copy()
    env.setdefault('ZIG_GLOBAL_CACHE_DIR',str(ROOT.parent/'zig-global-cache'))
    env.setdefault('ZIG_LOCAL_CACHE_DIR',str(ROOT.parent/'zig-local-cache'))
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        exe=Path(tmp)/'both.exe';c=Path(tmp)/'combined.c'
        (Path(tmp)/'ridge_prelude.h').write_text(prelude)
        c.write_text(west.replace('int main(','static int west_main(')+'\n#include "test_ridge_valley.c"\n')
        subprocess.run([str(ROOT.parent/'windows-tools/ziglang/zig.exe'),'cc','-std=c11','-O0',
            '-UNDEBUG','-Wall','-Wextra','-Werror','-I',str(HERE),'-I',tmp,str(c),'-o',str(exe)],
            cwd=ROOT,env=env,check=True)
        def run(rows,*args):
            text=''.join(' '.join(map(str,r))+'\n' for r in rows)
            return subprocess.run([str(exe),*args],input=text,text=True,stdout=subprocess.PIPE,
                                  check=True).stdout.splitlines()
        west_out=run(west_rows,'west')
        valley_out=run(valley_rows)
    assert west_out[-1]=='pass 62 10 1 2 7381'
    assert valley_out[-1].startswith('valley 1 101 24806 ')
    return dict(scope='Combined offline policy. Real host samples and real marker coordinates, '
        'QPC inferred from nearby guest log clocks. Measured callback ages when available, otherwise '
        'one modeled 18 ms callback per host publication. Measured launch native Y and horizontal '
        'radius. Other callbacks use the next guest draw. Identity matching and owner status agreement '
        'are assumed. Modeled corrections and three-step landing have not been observed live.',
        assembled_lf_sha256=hashlib.sha256(source.encode()).hexdigest(),
        west_rechecked=dict(approved=7304,air=72,holds=2,landed=7381),
        measured=report,model=dict(approved=24702,first_air=24703,air=101,confirmed=24806,
            guest_path_matches=int(valley_out[-1].split()[-1])),
        negative_tests=[l.split()[-1] for l in valley_out if l.startswith('reject ')]+
            ['outside_radius','wrong_height','not_matched','no_agreement','wrong_ground_action',
             'landing_without_agreement','repeated_ground'])


if __name__=='__main__':
    print(json.dumps(replay(),indent=2,allow_nan=False))
