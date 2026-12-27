"""Small, read-only Ridgeway trace fixture. Compilation requires explicit replay()."""
from bisect import bisect_left
import json
import math
import os
from pathlib import Path
import statistics
import subprocess
import tempfile

from ridge_west import HERE, integrate, policy
import valley_pause

from field_paths import LAB_ROOT as ROOT
LIVE=HERE.parents[1]/'Review/Expedition/Ridgeway/Live'


def _seconds(stamp):
    a,b,c=stamp.strip('[]').split(':')
    return 3600*int(a)+60*int(b)+float(c)


def fixture(folder=LIVE):
    folder=Path(folder)
    h={};guest=[];calls={};markers=[];ages={};holds=[];retries=[];areas=[[],[]]
    for i,name in enumerate(('HunterA','HunterB')):
        file=folder/(name+'.txt') if folder!=ROOT else ROOT/f'ridgeway{i}/log.txt'
        with file.open(errors='replace') as stream:
            for line in stream:
                if line<'[13:58:41.':continue
                if line>'[13:58:47.':break
                w=line.split()
                if len(w)<3:continue
                if w[1]=='[field]' and 'monster' in w:
                    area=int(w[w.index('monster')+1])
                    if not areas[i] or areas[i][-1]!=area:areas[i].append(area)
                if w[1]=='[glide]':
                    if i:guest.append((float(w[3]),int(w[5]),list(map(float,w[10:13])),w))
                    else:h[int(w[5])]=(float(w[6]),list(map(float,w[10:13])),int(w[7]),int(w[4]))
                elif not i and w[1]=='[hop-source]' and w[2]=='7379':
                    assert int(w[4])==25602 and float(w[6])-float(w[8])>8000
                    drop=list(map(float,(w[10],w[8],w[11])))
                elif i:
                    if w[1]=='[glide-flight]':
                        calls.setdefault(int(w[2]),[]).append((float(w[4]),*map(int,w[6::2])))
                    elif w[1]=='[flight-lift]' and w[2]=='7304':lift=w
                    elif w[1]=='[hop-check]' and w[2]=='7304':hop=w
                    elif w[1]=='[field-track]' and w[2]=='used':
                        markers.append((_seconds(w[0]),int(w[3]),list(map(float,w[7:10])),int(w[5])))
                    elif w[1]=='[glide-hold]':holds.append(int(w[2]))
                    elif w[1]=='[flight-retry]':retries.append((int(w[2]),float(w[4]),int(w[6])))
                    if w[1] in ('[replica-check]','[hop-check]') and 7369<=int(w[2])<=7381:
                        ages[int(w[2])]=float(w[w.index('age')+1])
    assert max(calls)==7368 and min(calls)==7274 and areas==[[5,6,2],[5,6,2]]
    assert holds==[7339,7366] and [(k,c) for k,_,c in retries]==[(7339,0),(7366,0)]
    assert drop==h[7379][1] and h[7303][1][::2]==h[7304][1][::2]
    assert [int(lift[k]) for k in (4,6,8,10,12)]==[7303,30,1,1,0]
    assert int(hop[4])==25602 and int(hop[24])==int(hop[26])==h[7304][2]
    assert float(hop[12])==float(lift[14]) and float(lift[18])==float(hop[16])
    assert float(lift[20])==h[7304][1][1] and abs(h[7304][1][1]-h[7303][1][1]-float(hop[10]))<.02
    times=[g[0] for g in guest]
    delta=statistics.median(t-_seconds(w[0]) for t,_,_,w in guest)
    epoch=h[7274][3]
    rows=[[epoch]];support=[];last=0.
    for k in range(7274,7382):
        tx,pos,hp,e=h[k]
        assert e==epoch and hp==h[7274][2]
        callbacks=calls.get(k,[]) if k<=7368 else [(ages.get(k,.021),0,0,0,0)]
        rows.append([hp,tx,*pos,len(callbacks)])
        for age,seen,agree,repeat,move in callbacks:
            now=tx+age
            assert now>last,(k,now,last)
            last=now
            t,gid,native,w=guest[bisect_left(times,now-.00005)]
            if k==7304:
                assert gid==k and int(w[9])==1 and int(w[7])==hp and float(w[6])==tx
                assert native[1]==float(hop[16]) and seen and agree and not move and not repeat
                first_draw=t
                native=[pos[0]+float(hop[20]),float(hop[12]),pos[2]]
            if k==7305:
                assert gid==k and math.dist(pos,native)<.03 and move==1
                catchup=round(1000*(t-first_draw),3)
            marker_at=0.;point=[0.,0.,0.]
            if k>7368:
                # Do not rely on sub-millisecond ordering in a wall-clock
                # log. Use the older real marker if arrival is ambiguous.
                when,seq,point,health=next(r for r in reversed(markers) if r[0]+delta<=now-.001)
                marker_at=when+delta
                assert health==hp
                ref=min(range(k-7,k+1),key=lambda u: math.dist(h[u][1],point))
                assert math.dist(h[ref][1],point)<1,(k,ref,point)
                support.append(dict(serial=k,age_ms=round(age*1000,3),measured_age=k in ages,
                                    marker=seq,path_serial=ref,marker_age_ms=round((now-marker_at)*1000,3)))
            rows.append([now,seen,agree,repeat,*native,marker_at,*point])
    report=dict(areas=areas,first_rise=7304,rise=float(hop[10]),age_ms=round(float(hop[8])*1000,3),
                baseline_draw_y=float(hop[16]),target_y=float(hop[18]),
                baseline_error=round(float(hop[18])-float(hop[16]),3),catchup_ms=catchup,
                unchanged_retries=[dict(serial=k,wait_ms=round(1000*t,3)) for k,t,_ in retries],
                last_air=7368,drop_serial=7379,drop=drop,tail_support=support)
    return rows,report


def replay(folder=LIVE,combat=None):
    if not __debug__:raise RuntimeError('Assertions required')
    rows,result=fixture(folder)
    if combat is None:combat=(ROOT/'ridgeway-release/hud_src/combat.h').read_text()
    prior=valley_pause.integrate(combat)
    assembled=integrate(prior)
    migration,rise=policy()
    gates=valley_pause.gates()
    suffix=(HERE/'ascent.h').read_text().strip()
    suffix=suffix[suffix.index('static bool retry_flight('):]
    assert all(assembled.count(x)==1 for x in (migration,rise,gates,suffix))
    ascent=assembled[assembled.index(rise):assembled.index(suffix)+len(suffix)]
    old=(HERE/'migration.h').read_text().strip()
    old=old[old.index('static int migration('):].replace('static int migration(','static int baseline(')
    prelude=(HERE/'test_ascent.c').read_text()
    for key,block in [('migration',migration+'\n'+old),('arrivals',gates),('ascent',ascent)]:
        marker=f'#include "{key}.h"'
        assert prelude.count(marker)==1
        prelude=prelude.replace(marker,block)
    env=os.environ.copy()
    env.setdefault('ZIG_GLOBAL_CACHE_DIR',str(ROOT.parent/'zig-global-cache'))
    env.setdefault('ZIG_LOCAL_CACHE_DIR',str(ROOT.parent/'zig-local-cache'))
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        exe=Path(tmp)/'west.exe'
        (Path(tmp)/'ridge_prelude.h').write_text(prelude)
        subprocess.run([str(ROOT.parent/'windows-tools/ziglang/zig.exe'),'cc','-std=c11','-O0',
            '-UNDEBUG','-Wall','-Wextra','-Werror','-I',str(HERE),'-I',tmp,
            str(HERE/'test_ridge_west.c'),'-o',str(exe)],cwd=ROOT,env=env,check=True)
        text=''.join(' '.join(map(str,row))+'\n' for row in rows)
        lines=subprocess.run([str(exe)],input=text,text=True,stdout=subprocess.PIPE,check=True).stdout.splitlines()
    assert lines[-1]=='pass 62 10 1 2 7381'
    return dict(scope='Offline decisions only. Through 7368 use logged callback ages and match flags. '
        '7304 uses measured native Y and XZ radius. Other native positions use the next guest draw. '
        'After 7368 the archived client stopped flight tracking. The continuation uses real owner '
        'poses and packet coordinates with measured callback ages where available, otherwise one '
        '21 ms callback per owner sample. Marker QPC is inferred from local log time. Previous '
        'identity matching, placeholder IDs and continuing travel are assumed. The west landing '
        'confirmation is modeled. Neither unchanged retry is counted as an advanced publication.',
        measured=result,approved=7304,prior_air=62,west_air=10,modeled_landing=7381,
        negative_lift=[l.split()[-1] for l in lines if l.startswith('reject ')],
        negative_tail=[l.split()[-1] for l in lines if l.startswith('tail ')]+
            ['no_agreement','stale','wrong_action','wrong_tip','early_confirmation','repeated_ground'])


if __name__=='__main__':
    print(json.dumps(replay(),indent=2,allow_nan=False))
