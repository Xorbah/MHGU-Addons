"""Audit interrupted and successful co-op runs without counting a reload as a hit."""
import csv
import json
import math
import re
from pathlib import Path

HERE=Path(__file__).resolve().parent
BASE=HERE.parents[1]/'Review/Expedition/Follow-up'


def seconds(line):
    h,m,s=map(float,line[1:13].split(':'))
    return h*3600+m*60+s


def quantiles(values):
    ordered=sorted(values)
    if not ordered:return None
    return {key:round(ordered[math.ceil(len(ordered)*q)-1],4)
            for key,q in [('median',.5),('p95',.95),('max',1.)]}


def audit(folder):
    host,guest=[(folder/(seat+'.txt')).read_text().splitlines() for seat in ('HunterA','HunterB')]
    for seat,trace in zip(('HunterA','HunterB'),(host,guest)):
        assert any('quest 10106, 2 hunter(s): monster 0' in line for line in trace)
        assert any('[exit] code 0' in line for line in trace)
        controls=(folder/(seat+' controls.txt')).read_text()
        assert not re.search(r'\b(poke|kill|warp|force|summon)\b',controls,re.I)
    # Do not count owner messages after a game explicitly leaves the session.
    disconnect=next((seconds(l) for l in host if '[ldn] node 1 ' in l and ' left ' in l),math.inf)
    def events(lines,verb):
        entries={}
        for row in lines:
            if seconds(row)>=disconnect or '[field-hit] '+verb not in row:continue
            key=int(row.split()[3])
            assert key not in entries
            entries[key]=(seconds(row),int(row.split()[5]))
        return entries
    sent=events(host,'sent')
    seen=events(guest,'received')
    assert sent and seen and set(seen)<=set(sent)
    assert all(seen[k][1]==sent[k][1] for k in seen)
    anchors=[l.split() for l in guest if '[field-anchor]' in l and seconds(l)<disconnect]
    labels=[l.split() for l in guest if '[damage] confirmed' in l and seconds(l)<disconnect]
    assert [int(r[2]) for r in anchors]==list(seen)
    assert [int(r[3]) for r in labels]==[amount for _,amount in seen.values()]
    for reference,label in zip(anchors,labels):
        center=list(map(float,reference[4:7]))
        offset=list(map(float,reference[8:11]))
        displayed=list(map(int,label[7:10]))
        assert max(abs(c+d-x) for c,d,x in zip(center,offset,displayed))<.71
    reloads=[]
    in_field=False
    for line in guest:
        if seconds(line)>=disconnect or (in_field and '[emsync] slot 1, area -1,' in line):break
        if '[emsync] slot 1, area 0,' in line and in_field:
            reloads.append([seconds(line),math.inf])
            in_field=False
        if '[emsync] slot 1, area 1,' in line:
            in_field=True
            if reloads and math.isinf(reloads[-1][1]):reloads[-1][1]=seconds(line)
    # Compare successive owner readings to numbered hits even for off-camera combat.
    # Unexplained HP changes stay separate. Do not fabricate a hit or an attacker.
    previous=None
    pending=0
    differences=[]
    for line in host:
        if seconds(line)>=disconnect:break
        fields=line.split()
        if '[field-hit] sent ' in line:pending+=int(fields[5])
        if '[field-track] sent ' not in line:continue
        current=int(fields[5])
        if previous is None:previous=current
        if previous==current:continue
        extra=previous-current-pending
        if extra:differences.append(dict(at=fields[0][1:-1],before=previous,after=current,
                                         numbered=pending,unattributed=extra))
        previous=current
        pending=0
    hidden={k for k,(at,_) in sent.items() if any(lo<=at<hi for lo,hi in reloads)}
    missing=set(sent)-set(seen)
    rows=[]
    with (folder/'observations.csv').open() as fp:
        for row in csv.DictReader(fp):
            r={k:float(v) for k,v in row.items()}
            if r['host_runs']!=1 or r['guest_runs']!=0:break
            rows.append(r)
    assert rows[0]['host_monsterHP']==rows[0]['guest_monsterHP']>0
    assert all(r[side+'_monsterRoom']==1 for r in rows for side in ('host','guest'))
    effects=[]
    for line in guest:
        if '[replica]' not in line or ' gap ' not in line:continue
        fields=line.split()
        age,before,after,hp,new,owner=map(float,[fields[i] for i in [4,6,8,10,12,14]])
        assert 0<=age<=.1801 and 0<=before-after<=160.11 and 0<new<=hp and 0<owner
        if new!=hp:assert new>=owner and hp-new<=240
        effects.append((before,after,hp,new,age))
    assert effects
    actual=[r for r in rows if r['host_monsterHP']<rows[0]['host_monsterHP']
            and max(r['host_interval'],r['guest_interval'])<=.15
            and abs(r['host_time']-r['guest_time'])<=.1]
    def window(part):
        def pos(r,side):return [r[side+'_m'+c] for c in 'xyz']
        return dict(samples=len(part),hp_gap=quantiles([abs(r['host_monsterHP']-r['guest_monsterHP']) for r in part]),
                    gap_world_units=quantiles([math.dist(pos(r,'host'),pos(r,'guest')) for r in part]))
    first_faint=next((r['guest_time'] for r in rows if not r['guest_hp']),math.inf)
    returns=[]
    for i,r in enumerate(rows):
        if r['guest_hp'] or i and not rows[i-1]['guest_hp']:continue
        back=next((j for j in range(i+1,len(rows)) if rows[j]['guest_x']<0 and
                   rows[j]['guest_hp']>0 and rows[j]['guest_z']>7000),None)
        if back is None:continue
        end=next((j for j in range(back+1,len(rows)) if not rows[j]['guest_hp']),len(rows))
        nearby=next((k for k in range(back,end) if math.dist(
            [rows[k]['guest_'+v] for v in 'xyz'],[rows[k]['host_m'+v] for v in 'xyz'])<1000.),None)
        observed=rows[back]
        returns.append(dict(camp_hp=int(observed['guest_hp']),
                            host_monster_hp=int(observed['host_monsterHP']),
                            guest_monster_hp=int(observed['guest_monsterHP']),
                            guest_rejoined_encounter=nearby is not None,
                            seconds_to_encounter=round(rows[nearby]['guest_time']-observed['guest_time'],2)
                                if nearby is not None else None))
    corrections=[l.split() for l in guest if '[replica] reacquired' in l]
    assert all(0<int(l[7])<=int(l[5])<=int(l[7])+240 for l in corrections)
    return dict(start_hp=rows[0]['host_monsterHP'],last_exclusive_owner_hp=rows[-1]['host_monsterHP'],
                last_follower_hp=rows[-1]['guest_monsterHP'],paired_observations=len(rows),
                guest_camp_reloads=len(reloads),camp_returns=returns,session_disconnected=math.isfinite(disconnect),
                hp_zero_on_both=rows[-1]['host_monsterHP']==rows[-1]['guest_monsterHP']==0,
                owner_hits=len(sent),guest_labels=len(seen),numbered_damage=sum(v for t,v in sent.values()),
                unassigned_hp_changes=differences,missed_during_camp_reload=sorted(missing&hidden),
                other_missing=sorted(missing-hidden),matched_latency_ms=quantiles([(t-sent[k][0])*1000 for k,(t,v) in seen.items()]),
                logged_corrections=dict(position=sum(a>b for a,b,*_ in effects),
                     health=sum(a>b for _,_,a,b,_ in effects),sample_age_s=quantiles([e[-1] for e in effects]),
                     reacquisitions=len(corrections)),
                before_first_faint=window([r for r in actual if r['guest_time']<first_faint]),
                after_camp_return=window([r for r in actual if r['guest_time']>first_faint and r['guest_hp']>0]))


def check_survey():
    stages=json.loads((BASE/'Map survey.json').read_text())
    assert len({s['stage'] for s in stages})==len(stages)
    from connections import Networks, check_clearance
    for stage in stages:
        rooms=stage['rooms']
        gates={room:[] for room in rooms}
        for record in stage['gates']:
            assert len(record['position'])==3 and all(map(math.isfinite,record['position']))
            current=gates[record['origin']]
            assert record['index']==len(current)
            current.append(record['target'])
        net=Networks.read(gates)
        assert list(map(list,net.trails))==stage['trails']
        assert list(map(list,net.parallel))==stage['parallel']
        assert list(map(list,net.directions))==stage['exits']
        assert list(map(list,net.one_way))==stage['one_way']
    frontier=next(s for s in stages if s['stage']=='m01')
    assert len(frontier['rooms'])==12 and len(frontier['exits'])==35
    assert len(frontier['trails'])==18 and frontier['one_way']==[[10,3]]
    for time in ('Day','Night'):
        folder=BASE/time
        archive=json.loads((folder/'Archive checks.json').read_text())
        scan=json.loads((folder/'Sightlines.json').read_text())
        assert scan['sha256']==archive['sha256'] and not any(scan['totals'].values())
        assert not scan['isolated_high_faces'] and not archive['camera_corridor_intrusions']
        assert archive['original_directions']==len(frontier['exits'])
        assert archive['supported_ends']==2*len(frontier['trails'])
        graph=Networks.read({a:[y for x,y in frontier['exits'] if x==a] for a in frontier['rooms']})
        check_clearance(json.loads((folder/'Trail clearance.json').read_text()),graph,{(10,3):380.})
        assert '[exit] code 0' in (folder/'Camera.txt').read_text()
        assert (folder/'Entrance.png').stat().st_size>0
    return dict(archives=len(stages),gates=sum(len(s['gates']) for s in stages),repeated_gates=[s['stage'] for s in stages if s.get('parallel')],
                missing_arrivals=[s['stage'] for s in stages if s.get('arrival_missing')],
                one_way_stages=sum(bool(s.get('one_way')) for s in stages))


if __name__=='__main__':
    report=dict(survey=check_survey())
    for folder in sorted(BASE.glob('*/observations.csv')):
        report[folder.parent.name]=audit(folder.parent)
    first=report['First attempt']
    assert first['session_disconnected'] and not first['hp_zero_on_both']
    assert first['owner_hits']==133 and first['guest_labels']==126
    assert first['missed_during_camp_reload']==list(range(28,35)) and not first['other_missing']
    run=report['Retest']
    assert run['start_hp']==1400 and run['hp_zero_on_both'] and not run['session_disconnected']
    assert run['owner_hits']==run['guest_labels']==698 and run['numbered_damage']==1389
    assert len(run['unassigned_hp_changes'])==11
    assert all(p['unattributed']==1 and not p['numbered'] for p in run['unassigned_hp_changes'])
    assert run['guest_camp_reloads']==len(run['camp_returns'])==2
    assert run['camp_returns'][0]['guest_rejoined_encounter']
    assert run['logged_corrections']['reacquisitions']>0
    for i,name in enumerate(('HunterA','HunterB')):
        folder=BASE/'Retest'
        log=(folder/(name+'.txt')).read_text()
        assert 'context: town' in log.split('monster -1 ')[-1] and 'monster -1 ' in log
        assert 'hub server list requests out: 0' in log
        for shot in ('Departure','Stamp','Objective','Results','Regroup','Rewards','Box'):
            assert (folder/f'{shot}{i}.png').read_bytes().startswith(b'\x89PNG\r\n\x1a\n')
    run['both_returned_to_hub']=True
    (BASE/'Measurements.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))
