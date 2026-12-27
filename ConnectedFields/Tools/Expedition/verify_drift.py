"""Audit both ends of a local hunt and preserve separate drift measurements."""
import hashlib
import math
import json
from pathlib import Path
import re
from drift_metrics import assess, _ms, _delta, _read
from verify_refinement import packets, check_png

HERE=Path(__file__).resolve().parent
BASE=HERE.parents[1]/'Review/Expedition'
REVIEW=BASE/'Drift'
CHECK=re.compile(r'\[replica-check\] (\d+) age ([\d.]+) before ([\d.]+) after ([\d.]+) agree (\d) valid (\d) bridge (\d+) hp (\d+) owner (\d+)')


def recoveries(folder):
    """Wait for three consecutive fresh close readings after each large gap."""
    sent=_read(folder/'HunterA.txt','sent')[1]
    used=_read(folder/'HunterB.txt','used')[1]
    start=next(iter(sent.values()))[1]
    group=None
    rows=[]
    for key,(at,hp,_,native) in used.items():
        if key not in sent or not 0<hp<start:continue
        tx,_,owner,_=sent[key]
        if not 0<=_delta(at,tx)<=50:continue
        gap=math.dist(native,owner)
        if group is None:
            if gap<=1400:continue
            group=dict(first=key,peak=0.,above=0,below_1400_ms=None,three_close_ms=None)
            rows.append(group)
            begin=at
            close=0
            previous=0
            last=at
        group['peak']=max(group['peak'],round(gap,2))
        group['above']+=int(gap>1400)
        if gap<=1400 and group['below_1400_ms'] is None:
            group['below_1400_ms']=_delta(at,begin)
        if key!=previous+1 or not 0<=_delta(at,last)<=250:close=0
        close=close+1 if gap<=100 else 0
        previous,last=key,at
        if close>=3:
            group['three_close_ms']=_delta(at,begin)
            group=None
    return rows


def corrections(lines,start_hp):
    rows=[]
    for line in lines:
        if '[replica-check]' not in line:continue
        match=CHECK.search(line)
        assert match,line
        seq,age,before,after,agree,valid,bridge,hp,owner=map(float,match.groups())
        assert 0<=age<=.1801 and 0<hp<=99999 and 0<owner<=99999
        assert -.11<=before-after<=160.11
        if not valid:assert before==after
        if before>=1400.1 and valid:assert agree and bridge>=5
        if owner<start_hp:rows.append((seq,age,before,after,valid,bridge))
    assert rows
    moved=[r for r in rows if r[4] and r[2]-r[3]>.11]
    assert moved
    return dict(scope='Sampled checks, including every distinct eligible reading over 350 units. Before and after refer to one correction, not independent observations.',
                rollbacks=sum('[rollback]' in l for l in lines),
                logged=len(rows),correcting=len(moved),bridge_steps=sum(r[5]>=5 for r in moved),
                largest_step=round(max(r[2]-r[3] for r in moved),2),
                pauses=sum('[replica] pause ' in l for l in lines),
                resets=sum('[replica] released identity' in l for l in lines),
                reacquisitions=sum('[replica] reacquired ' in l for l in lines))


def receipts(host,guest):
    sent,seen=packets(host,'sent'),packets(guest,'received')
    assert sorted(sent)==list(range(1,len(sent)+1)) and sent
    assert set(seen)<=set(sent) and all(sent[k][:2]==seen[k][:2] for k in seen)
    missing=set(sent)-set(seen)
    recaps=[]
    for line in guest:
        if '[field-recap]' not in line:continue
        upto,count,amount=map(int,re.search(r'through (\d+) count (\d+) total (\d+)',line).groups())
        ids=sorted(k for k in missing if k<=upto)
        assert count==len(ids) and sum(sent[k][1] for k in ids)==amount
        recaps.append(dict(events=ids,amount=amount))
        missing.difference_update(ids)
    hp=[int(l.split()[5]) for l in host if '[field-track] sent ' in l]
    markers=[int(l.split()[5]) for l in guest if '[field-track] used ' in l]
    assert hp and markers and hp[0]>hp[-1]
    return dict(owner_events=len(sent),received=len(seen),recaps=recaps,missing=sorted(missing),
                start=hp[0],end=hp[-1],marker_end=markers[-1],loss=hp[0]-hp[-1],
                damage=sum(v[1] for v in sent.values()),
                guest_total=sum(v[1] for v in seen.values())+sum(x['amount'] for x in recaps),
                neutral=sum(v[1] for v in sent.values() if v[0]=='[field-loss]'))


def audit(folder, *, area_one=False):
    traces=[]
    for seat in ['HunterA','HunterB']:
        lines=(folder/(seat+'.txt')).read_text(errors='replace').splitlines()
        assert any('quest 10106, 2 hunter(s): monster 0,' in l for l in lines)
        assert any('[exit] code 0' in l for l in lines)
        assert any('[replica] '+('publisher' if not traces else 'follower')+' ready' in l for l in lines)
        controls=(folder/seat/'input.txt').read_text()
        assert not re.search(r'\b(poke|warp|summon|kill|force)\b',controls,re.I)
        last=max(i for i,l in enumerate(lines) if '[field-track]' in l)
        assert not any('[ldn]' in l and ('disconnected' in l or ' left ' in l) for l in lines[:last])
        for path in (folder/seat).glob('*.png'):check_png(path)
        traces.append(lines)
    measured=assess(folder)
    trip={kind:0 for kind in ('air','landing','rewind')}
    combat=[line for line in traces[0] if '[field-track] sent ' in line and
            0<int(line.split()[5])<measured['starting_hp']]
    peak=max(float(line.split()[8]) for line in combat)
    trip.update(owner_peak=peak,owner_high_markers=sum(float(line.split()[8])>1800 for line in combat))
    window=dict(first=combat[0].split()[0],last=combat[-1].split()[0],
                elapsed_ms=_delta(_ms(combat[-1]),_ms(combat[0])),sent=len(combat))
    for line in traces[1]:
        if '[migration]' not in line:continue
        words=line.split()
        trip[words[2]]+=1
        if words[2]=='air':assert int(words[5])==0x6402
        if words[2]=='landing':
            x,y,z=map(float,words[9:12])
            original=abs(y+45)<=240 and (x-12750)**2+(z+3350)**2<=1000**2
            if not original and area_one:
                from glide_flight import _boundary_end,_arrival_one,_parallel_end,_north_end
                assert any(gate((x,y,z)) for gate in (_boundary_end,_parallel_end,_arrival_one,_north_end))
            else:
                assert original
            assert trip['air']>=3
            trip['landing_time']=words[0]
            last_used=next(row for row in reversed(traces[1]) if '[field-track] used ' in row)
            trip['post_landing_ms']=_delta(_ms(last_used),_ms(line))
        if words[2]=='rewind':assert trip['landing']
    return dict(window=window,movement=measured,recoveries=recoveries(folder),corrections=corrections(traces[1],measured['starting_hp']),
                damage=receipts(*traces),migration=trip)


def quest_reads(folder):
    """Compare both clients' recorded quest pointers to the native quest log."""
    by_seat={}
    for name in ['HunterA','HunterB']:
        text=(folder/(name+'.txt')).read_text(errors='replace')
        native={int(q) for q in re.findall(r'\[hpscale\] quest (\d+), 2 hunter\(s\): monster 0,',text)}
        assert native=={10106}
        second=0
        next_read=0x1a8ad90
        results=[]
        for address,value in re.findall(r'\[peek\] ([0-9a-f]+): ([0-9a-f]+)',text):
            a,v=int(address,16),int(value,16)
            if a==0x1a8ad90:
                assert v
                second=next_read=v+0xa4
            elif a==next_read and a==second:
                assert v
                next_read=v+8
            elif a==next_read:
                assert v in native
                results.append(v)
                next_read=0x1a8ad90
        assert len(results)>=3
        by_seat[name]=results
    return by_seat


def validate_run(live):
    markers=live['movement']['marker']
    assert markers['samples']>=1000 and not markers['missing_owner_marker']
    assert not markers['sustained_over_1400'] and live['movement']['paired']['samples']
    damage=live['damage']
    assert not damage['missing'] and damage['end']==damage['marker_end']
    assert damage['loss']==damage['damage']==damage['guest_total']
    if live['migration']['owner_peak']>9000:
        assert live['migration']['landing'] and live['migration']['air']>=3


if __name__=='__main__':
    trials=json.loads((REVIEW/'Leaps.json').read_text())
    assert trials['policy']==hashlib.sha256((HERE/'replica.h').read_bytes()).hexdigest()
    flights=json.loads((REVIEW/'Migration.json').read_text())
    assert flights['policy']==hashlib.sha256((HERE/'migration.h').read_bytes()).hexdigest()
    assert flights['quest_guard']==hashlib.sha256((HERE/'quest_guard.h').read_bytes()).hexdigest()
    for name in ('drift','relay'):
        trial=flights[name]
        assert trial['initial_air_decisions']>=3 and trial['landing_confirmation_ms']>=65
        assert trial['delayed_air_rejections']>0
    live=audit(REVIEW/'Retest')
    first=audit(REVIEW/'Local')
    before,after=[json.loads((REVIEW/name/'Build.json').read_text()) for name in ('Local','Retest')]
    assert before['hud']!=after['hud']
    assert all(before[k]==after[k] for k in ('collision','quest','shader','stage'))
    archived=json.loads((REVIEW/'Rollback.json').read_text())
    assert archived['policy']==hashlib.sha256((HERE/'rollback.h').read_bytes()).hexdigest()
    assert archived['authorizations']==1 and len(archived['confirmations'])>=5
    assert 140<=archived['authorization_delay_ms']<=800
    rewind=audit(REVIEW/'Rewind')
    assert any(gap['first']==archived['onset_marker'] and gap['peak']>7000 for gap in rewind['recoveries'])
    release=audit(REVIEW/'Release')
    build=json.loads((REVIEW/'Release/Build.json').read_text())
    assert all(after[k]==build[k] for k in ('collision','quest','shader'))
    assert build['stage']==json.loads((BASE/'North/Final/Night/Bank checks.json').read_text())['sha256']
    for seat in ('HunterA','HunterB'):
        lines=(REVIEW/'Release'/(seat+'.txt')).read_text(errors='replace')
        assert 'trailfix-test/engine_modules/CircularHUD/CircularHUD.dll' in lines
        assert 'ribbon2-night/mods/Connected Frontier/romfs' in lines
    validate_run(live)
    validate_run(release)
    assert release['migration']['landing']>=1 and release['migration']['post_landing_ms']>=105000
    result=dict(rollback_replay=archived,rewind_trial=rewind,release=release,quest_reads=quest_reads(REVIEW/'Retest'),previous=assess(BASE/'Return/Local'),earlier=assess(BASE/'Refinement/Local'),
                first_trial=first,current=live,stationary_replay=trials,migration_replay=flights)
    (REVIEW/'Verification.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    print(release)
