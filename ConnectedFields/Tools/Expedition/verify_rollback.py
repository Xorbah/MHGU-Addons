"""Replay one same-PC ground rollback on the recorded marker clock."""
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import tempfile

from drift_metrics import _delta, _read
from field import ROOT

HERE=Path(__file__).resolve().parent
BASE=HERE.parents[1]/'Review/Expedition/Drift'


def observations(folder):
    _,sent=_read(folder/'HunterA.txt','sent')
    _,used=_read(folder/'HunterB.txt','used')
    native_hp={}
    with (folder/'HunterB.txt').open(encoding='utf-8-sig') as fp:
        for line in fp:
            if '[field-track] used ' not in line:continue
            words=line.split()
            assert words[10]=='native'
            native_hp[int(words[3])]=int(words[11])
    rows={}
    for seq,(rx,seen_hp,seen_pos,guest) in used.items():
        if not 2480<=seq<=3032 or seq not in sent:continue
        tx,hp,owner,_=sent[seq]
        assert hp==seen_hp and owner==seen_pos
        if not 0<=_delta(rx,tx)<=180:continue
        if rows:
            prior=next(reversed(rows))
            if seq<=prior or tx<=rows[prior][1] or rx<rows[prior][2]:continue
        rows[seq]=[seq,tx,rx,hp,*owner,native_hp[seq],*guest]
    return rows


def gap(row):
    return math.dist(row[4:7],row[8:11])


def replay():
    rows=observations(BASE/'Rewind')
    start=rows[2627]
    assert gap(rows[2626])<10 and rows[2626][7]==1134
    assert start[3]==1134 and start[7]==1138 and gap(start)>4300
    assert all(rows[i][7:]==start[7:] for i in range(2627,2632))
    exact=[seq for seq,r in rows.items() if seq<2627 and r[3:7]==start[7:]]
    assert exact and rows[2631][2]-start[2]>=140
    recovered=next(i for i,r in rows.items() if i>2627 and gap(r)<200)
    data=''.join(' '.join(map(str,r))+'\n' for r in rows.values())
    env=os.environ.copy()
    for key,name in [('ZIG_GLOBAL_CACHE_DIR','zig-global-cache'),('ZIG_LOCAL_CACHE_DIR','zig-local-cache')]:
        env.setdefault(key,str(ROOT.parent/name))
    zig=ROOT.parent/'windows-tools/ziglang/zig.exe'
    with tempfile.TemporaryDirectory(dir=ROOT) as folder:
        exe=Path(folder)/'rollback.exe'
        subprocess.run([str(zig),'cc','-std=c11','-O0','-UNDEBUG','-Wall','-Wextra','-Werror',
                        str(HERE/'test_rollback.c'),'-o',str(exe)],check=True,cwd=ROOT,env=env)
        output=subprocess.run([str(exe)],input=data,text=True,stdout=subprocess.PIPE,check=True).stdout
    release,summary=output.splitlines()
    confirmed,anchor,tx,rx=map(int,release.split())
    assert summary==f'passed {len(rows)}'
    assert (confirmed,tx,rx)==(2631,*rows[2631][1:3])
    assert rows[anchor][3]==start[7] and math.dist(rows[anchor][4:7],start[8:])<200
    assert 500<=start[1]-rows[anchor][1]<=12000
    return dict(scope='Compiled authorization policy replay of Rewind/HunterA.txt and Rewind/HunterB.txt. '
                      'Marker coordinates and times stand in for same-PC owner samples. Matched is modeled '
                      'as a separation under 200 units. Joined fresh markers supply agreement. Recorded '
                      'guest positions and HP are retained even after authorization. No game writes or '
                      'estimate of subsequent live drift.',
                policy=hashlib.sha256((HERE/'rollback.h').read_bytes()).hexdigest(),
                paired_markers=len(rows),first_marker=min(rows),last_marker=max(rows),
                age_limit_ms=180,max_age_ms=max(r[2]-r[1] for r in rows.values()),
                previous_gap=round(gap(rows[2626]),3),onset_marker=2627,
                owner_position=start[4:7],owner_hp=start[3],
                guest_position=start[8:11],guest_hp=start[7],onset_gap=round(gap(start),3),
                exact_historical_markers=[min(exact),max(exact)],
                matched_history_marker=anchor,history_age_ms=start[1]-rows[anchor][1],
                confirmations=list(range(2627,confirmed+1)),authorization_marker=confirmed,
                authorization_delay_ms=rx-start[2],authorizations=1,
                original_next_near_marker=recovered,original_time_to_near_ms=rows[recovered][2]-start[2],
                rejected=['no prior lock','empty history','old lock','expired history','no agreement',
                          'unseen HP','different historical position','no HP increase','stale reading',
                          'future reading','changed identity','duplicate sequence','nonfinite position',
                          'dead owner','interrupted agreement','owner discontinuity','five readings in 80 ms'])


if __name__=='__main__':
    result=replay()
    (BASE/'Rollback.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))
