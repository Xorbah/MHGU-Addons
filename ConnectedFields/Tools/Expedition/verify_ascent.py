"""Check the two Pool departures, the 6600 repeat and the ground publication gate."""
from bisect import bisect_left
import json
import math
import os
from pathlib import Path
import re
import subprocess
import tempfile

from glide_draws import read_draws
from verify_arrivals import HERE, ROOT, _sha, _sources

POOL=HERE.parents[1]/'Review/Expedition/Recovery/Pool'


def owner_gate(folder=POOL):
    """Source-only verification of the independently sampled transform gate."""
    def expression(path):
        local=path.read_text()
        publish=local[local.index('static void local_publish('):local.index('static void local_after_collision(')]
        assert publish.count('local_page->owner_agrees=')==1
        assert publish.index('local_page->sample=p;')<publish.index('local_page->owner_agrees=')<publish.index('flight_note(')
        rhs=re.search(r'local_page->owner_agrees=([^;]+);',publish)[1]
        return ''.join(rhs.split())
    archived=Path(folder)/'Source/local_pair.h'
    current=HERE/'local_pair.h'
    proof='&&guest(info+0x40,status_pos,sizeofstatus_pos)&&separation(status_pos,p.pos)<32.f'
    assert expression(archived)=='local_page->action==GU_TRAVEL'+proof
    assert expression(current)=='(local_page->action==GU_TRAVEL||echo_ground(p.pos))'+proof
    local=current.read_text()
    assert 'echo=echo_step(&echoes,epoch,p,now,action,pos,before,close_match,corroborated,owner_agrees);' in local
    assert 'if(lift)pos[1]=p.pos[1];' in local
    return dict(scope='Source inspection only. No inference about live status memory or an actual correction.',
        old_travel_only=True,ground_included=True,requires_status_read=True,strict_distance_limit=32,
        old_source=_sha(archived),current_source=_sha(current))


def _fixture(folder):
    host={r.serial:r for r in read_draws(folder/'HunterA.txt')}
    guest=read_draws(folder/'HunterB.txt')
    times=[g.now for g in guest]
    source=_sources(folder)
    callbacks,edges={},{}
    for line in (folder/'HunterB.txt').read_text(errors='replace').splitlines():
        if '[glide-flight]' in line:
            w=line.split()
            callbacks.setdefault(int(w[2]),[]).append((float(w[4]),*map(int,w[6::2])))
        elif '[hop-check]' in line:
            w=line.split()
            if int(w[2]) in (6574,8602):
                assert int(w[4])==0x6402 and int(w[6])==0 and int(w[22])==1
                assert int(w[24])==int(w[26])==1287
                edges[int(w[2])]=dict(age=float(w[8]),rise=float(w[10]),native_y=float(w[12]),
                    regular_y=float(w[14]),shown_y=float(w[16]),target_y=float(w[18]),xz=float(w[20]))
    data,departures=[],[]
    for start,lift,end in ((6544,6574,6602),(8572,8602,8604)):
        epoch=host[start].epoch
        data.append([epoch,lift,end-start+1])
        for k in range(start,end+1):
            h=host[k]
            calls=callbacks.get(k,[])
            assert h.epoch==epoch and epoch and h.hp==1287
            data.append([k,h.hp,h.published,*h.actor,len(calls)])
            for age,seen,match,repeat,move in calls:
                now=h.published+age
                g=guest[bisect_left(times,now)]
                assert g.hp==h.hp and 0<=g.now-now<.10
                xyz=list(g.actor)
                if k==lift:
                    edge=edges[k]
                    a=host[k-1]
                    assert len(calls)==1 and age==edge['age'] and seen and match and not repeat
                    assert math.dist(source[k]['pos'],h.actor)<.03 and source[k]['before']==a.actor[1]
                    assert h.actor[::2]==a.actor[::2] and abs(h.actor[1]-a.actor[1]-edge['rise'])<.02
                    assert edge['regular_y']==edge['shown_y']==g.actor[1] and h.actor[1]==edge['target_y']
                    # Reconstruct the logged pre-correction radius along the
                    # observed XZ direction. The gate only tests its norm.
                    radius=math.dist(g.actor[::2],h.actor[::2])
                    assert radius>0
                    xyz=[h.actor[j]+(g.actor[j]-h.actor[j])*edge['xz']/radius for j in range(3)]
                    xyz[1]=edge['native_y']
                    departures.append(dict(first_armed=start,serial=k,host_frame=h.frame,guest_frame=g.frame,
                        previous=list(a.actor),host=list(h.actor),recorded_guest=list(g.actor),edge=edge,
                        observed_y_error=round(h.actor[1]-g.actor[1],3),eligible_y=h.actor[1],
                        next_air=k+1,callback_age_ms=round(age*1000,3)))
                data.append([now,seen,match,repeat,move,*xyz])
    first,second=callbacks[6600]
    assert first[3:]==(0,1) and second[3:]==(1,1) and not callbacks.get(6601)
    now=host[6600].published+second[0]
    lag=(host[6601].published-now)*1000
    assert 0<lag<1.5
    retry=dict(serial=6600,repeat_age_ms=round(second[0]*1000,3),retry_budget_ms=1.5,
        next_sample=6601,next_sample_timestamp_delta_ms=round(lag,3),first_later_observed=6602,
        unchanged_page_hold_once=True,modeled_next_sample_accepted=True)
    return data,departures,retry


def replay(folder=POOL):
    """Run the recorded callback replay and return JSON-compatible evidence."""
    if not __debug__:
        raise RuntimeError('Ascent verification requires assertions')
    folder=Path(folder)
    data,departures,retry=_fixture(folder)
    env=os.environ.copy()
    env.setdefault('ZIG_GLOBAL_CACHE_DIR',str(ROOT.parent/'zig-global-cache'))
    env.setdefault('ZIG_LOCAL_CACHE_DIR',str(ROOT.parent/'zig-local-cache'))
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        exe=Path(tmp)/'ascent.exe'
        subprocess.run([str(ROOT.parent/'windows-tools/ziglang/zig.exe'),'cc','-std=c11','-O0',
            '-UNDEBUG','-Wall','-Wextra','-Werror',str(HERE/'test_ascent.c'),'-o',str(exe)],
            cwd=ROOT,env=env,check=True)
        text=''.join(' '.join(map(str,row))+'\n' for row in data)
        out=subprocess.run([str(exe)],input=text,text=True,check=True,stdout=subprocess.PIPE).stdout
    controls={6574:[],8602:[]}
    retried=[]
    for line in out.splitlines():
        w=line.split()
        if w[0]=='retry_reject':
            retried.append(w[1])
        elif w[0]=='reject':
            controls[int(w[1])].append(w[2])
        else:
            assert w[0]=='lift'
            event,=[d for d in departures if d['serial']==int(w[1])]
            event.update(armed_before=int(w[2]),armed_after=int(w[3]))
    assert len(departures)==2 and all(d['armed_after']==d['armed_before']+1 for d in departures)
    assert controls[6574]==controls[8602] and len(set(controls[6574]))==21 and len(set(retried))==12
    return dict(scope='Pool owner publications and guest callback ages, path and match flags. The two '
        'first rises use the logged native height and XZ radius. Other poses use the next guest draw. '
        'Previous identity matching, owner status agreement, substitute IDs and continuous travel are '
        'assumed. The 6601 timestamp is the beginning of owner sampling. Timely publication and the '
        'new path match are modeled, not measured. Neither timing nor game writes are simulated.',
        policy=_sha(HERE/'ascent.h'),test=_sha(HERE/'test_ascent.c'),capture=folder.name,
        departures=departures,retry=retry,negative_tests=controls[6574],
        retry_negative_tests=retried,owner_gate=owner_gate(folder))


if __name__=='__main__':
    print(json.dumps(replay(),indent=2,allow_nan=False))
