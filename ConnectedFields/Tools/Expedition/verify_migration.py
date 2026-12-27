"""Replay two real Area 5 to 2 flights against the compiled migration policy."""
import csv
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import tempfile

from drift_metrics import _read
from field import ROOT

HERE=Path(__file__).resolve().parent
BASE=HERE.parents[1]/'Review/Expedition/Drift'
TRAVEL=0x6402
NONE,AIR,LAND,REWIND=range(4)


def drift():
    folder=BASE/'Local'
    frames,sent=_read(folder/'HunterA.txt','sent')
    _,used=_read(folder/'HunterB.txt','used')
    with (folder/'HunterA/hunt.csv').open() as f:
        actions=[[int(row['frame']),frames[int(row['frame'])],int(row['act'])]
                 for row in csv.DictReader(f) if int(row['act'])==TRAVEL]
    first=next(i for i,(_,_,pos,_) in sent.items() if pos[1]>1800)
    markers=[]
    skipped=0
    for i,(tx,hp,owner,_) in sent.items():
        if i<first-4 or tx-sent[first][0]>105000:continue
        if i not in used:
            skipped+=1
            continue
        rx,seen,marker,guest=used[i]
        assert seen==hp and owner==marker
        markers.append([i,tx,rx,hp,*owner,*guest])
    return dict(markers=markers,actions=actions,unpaired_or_late=skipped)


def trial(exe,fixture):
    # Use identical eligibility on both archived streams. Timestamp order is
    # occasionally inverted by one millisecond at the logging boundary.
    rows=[row for row in fixture['markers'] if 0<=row[2]-row[1]<=180]
    skipped=fixture.get('unpaired_or_late',0)+len(fixture['markers'])-len(rows)
    actions=[time for _,time,act in fixture['actions'] if act==TRAVEL]
    first=next(i for i,r in enumerate(rows) if r[5]>1800)
    landing=next(i for i,r in enumerate(rows) if i>first and r[5]<1000)
    delayed=next(i for i,r in enumerate(rows) if r[8]>1800)
    times=[r[1] for r in rows]
    assert min(actions)<=times[0] and max(actions)>times[first]
    assert first>=3 and landing+2<len(rows) and max(r[5] for r in rows)>9500
    assert math.dist(rows[0][4:7],rows[0][7:10])<100
    assert all(0<=r[2]-r[1]<=180 for r in rows)
    assert all(a[0]<b[0] and a[1]<b[1] and a[2]<=b[2] for a,b in zip(rows,rows[1:]))
    # The host controller stopped sampling actions partway through Drift.
    # Model 0x6402 until the landing is stable, then a non-migration action.
    until=max(times[landing+2],max(actions))
    source=''.join(' '.join(map(str,[*row,TRAVEL if row[1]<=until else 0]))+'\n' for row in rows)
    proc=subprocess.run([str(exe)],input=source,text=True,stdout=subprocess.PIPE,check=True)
    results=[tuple(map(int,line.split())) for line in proc.stdout.splitlines()]
    assert [r[0] for r in results]==[r[0] for r in rows]
    moves=[r[1] for r in results]
    assert moves[:first+1]==[NONE]*(first+1)
    assert moves[first+1:landing]==[AIR]*(landing-first-1)
    assert moves[landing:landing+3]==[NONE,NONE,LAND] and moves.count(LAND)==1
    assert [r[3] for r in results[landing:landing+2]]==[1,2]
    assert results[landing-1][2]>=3
    assert all(m in (NONE,REWIND) for m in moves[landing+3:])
    # Replay the original delayed guest trajectory without applying decisions
    # to later rows. Count policy responses, never pretend these are live fixes.
    rewind=[]
    for i in range(landing+3,len(rows)):
        r=rows[i]
        displaced=math.dist(r[4:7],r[7:10])>950 or abs(r[5]-r[8])>600
        assert moves[i]==(REWIND if displaced else NONE),(r,moves[i])
        if moves[i]==REWIND:rewind.append(i)
    delayed_air=[i for i in rewind if rows[i][8]>1800]
    assert delayed_air
    intervals=[b-a for a,b in zip(times,times[1:landing+3])]
    return dict(owner_high_marker=rows[first][0],first_air_decision=rows[first+1][0],
                landing_marker=rows[landing][0],landing_decision=rows[landing+2][0],
                landing_confirmation_ms=rows[landing+2][2]-rows[landing][2],
                last_ground=rows[first-1][4:7],first_landing=rows[landing][4:7],
                owner_peak=max(r[5] for r in rows),guest_peak=max(r[8] for r in rows),
                takeoff_interval_ms=[min(intervals),max(intervals)],paired_markers=len(rows),
                unpaired_or_late=skipped,
                initial_air_decisions=moves.count(AIR),rewind_challenges=len(rewind),
                delayed_air_rejections=len(delayed_air),
                high_threshold=1800,guest_high_delay_ms=rows[delayed][2]-times[first],
                action_samples_ms_relative_to_takeoff=[time-times[first] for time in actions],
                assumed_travel_after_last_action_ms=until-max(actions))


def replay():
    env=os.environ.copy()
    for variable,folder in [('ZIG_GLOBAL_CACHE_DIR','zig-global-cache'),('ZIG_LOCAL_CACHE_DIR','zig-local-cache')]:
        env.setdefault(variable,str(ROOT.parent/folder))
    zig=ROOT.parent/'windows-tools/ziglang/zig.exe'
    with tempfile.TemporaryDirectory(dir=ROOT) as temp:
        exe=Path(temp)/'migration.exe'
        subprocess.run([str(zig),'cc','-std=c11','-O0','-UNDEBUG','-Wall','-Wextra','-Werror',
                        str(HERE/'test_migration.c'),'-o',str(exe)],check=True,cwd=ROOT,env=env)
        measured=trial(exe,drift())
        earlier=trial(exe,json.loads((BASE/'Relay markers.json').read_text()))
    return dict(scope='Policy replay on archived same-PC marker timestamps and rounded positions. '
                      'No interpolation or native game writes. Marker cadence is slower than 30 Hz. '
                      'Each matched marker substitutes for a corroborated local sample. A prior ground lock '
                      'and constant identity are assumed. Action 0x6402 is held through landing confirmation '
                      'where the host action trace ends early. Original guest positions are supplied again '
                      'at every observation, so rewind challenges count decisions, not live corrections.',
                policy=hashlib.sha256((HERE/'migration.h').read_bytes()).hexdigest(),
                quest_guard=hashlib.sha256((HERE/'quest_guard.h').read_bytes()).hexdigest(),
                quest_tests=dict(allowed=10106,null_pointers=2,other_ids_rejected=7),
                negative_tests=['unmatched departure','missing agreement','wrong action','outside route',
                                'invalid altitude or landing','stale or future sample','identity change',
                                'duplicate serial','zero HP','nonfinite position','expired recovery','owner jump'],
                drift=measured,relay=earlier)


if __name__=='__main__':
    report=replay()
    (BASE/'Migration.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))
