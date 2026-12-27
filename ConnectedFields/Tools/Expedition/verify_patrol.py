"""Compare two real Local Play captures. Keep battle events separate from HP loss."""
from bisect import bisect_left
import csv
import hashlib
import json
import math
from pathlib import Path
import re

from field import HERE, ROOT

EVIDENCE = HERE.parents[1] / 'Review/Expedition/Night patrol'
PAIR = ('HunterA', 'HunterB')


def stamp(line):
    h,m,s = line[1:13].split(':')
    return int(h)*3600 + int(m)*60 + float(s)


def describe(numbers):
    ordered = sorted(numbers)
    assert ordered
    return {key: round(ordered[math.ceil(len(ordered)*q)-1], 4)
            for key,q in [('median',.50), ('p95',.95), ('max',1.)]}


def compare(folder):
    traces = []
    packets = []
    counts = {}
    other = []
    for player, direction in zip(PAIR, ('sent','received')):
        lines = (folder / (player+'.txt')).read_text().splitlines()
        traces.append(lines)
        assert any('quest 10106, 2 hunter(s): monster 0' in s for s in lines)
        assert any('[exit] code 0' in s for s in lines)
        assert any('hub server list requests out: 0' in s for s in lines)
        events = {}
        rendered = []
        for line in lines:
            p = re.search(r'\[field-hit\] (\w+) (\d+) amount (\d+)',line)
            if p:
                mode,serial,value=p.groups()
                assert mode==direction and int(serial) not in events
                events[int(serial)]=(int(value),stamp(line))
            d = re.search(r'\[damage\] (\w+) (\d+) target (\w+)', line)
            if d:
                kind,value,target=d.groups()
                rendered.append((kind,int(value),target))
        # The pair channel carries only large monsters. The normal HUD
        # can also observe small monsters on other target pointers.
        local = [r for r in rendered if (r[0]=='confirmed')==(direction=='received')]
        assert [r[1] for r in local]==[v[0] for v in events.values()]
        targets={r[2] for r in local}
        excluded=[r for r in rendered if r[2] not in targets]
        assert len(excluded)+len(local)==len(rendered)
        other.append(dict(hunter=player,other_target_hits=len(excluded),other_target_damage=sum(r[1] for r in excluded)))
        if direction=='sent':
            for kind,amount,_ in local:
                entry=counts.setdefault(kind,dict(hits=0,damage=0))
                entry['hits']+=1
                entry['damage']+=amount
        packets.append(events)
    host,guest=packets
    assert host and set(host)==set(guest)==set(range(1,len(host)+1))
    assert all(guest[k][0]==v[0] for k,v in host.items())
    lag=[(guest[k][1]-v[1])*1000 for k,v in host.items()]
    return dict(matching_hits=len(host),confirmed_damage=sum(v[0] for v in host.values()),
                by_source=counts,excluded=other,hit_delivery_ms=describe(lag)),traces


def baseline():
    folder=EVIDENCE/'Baseline'
    result,traces=compare(folder)
    for name in PAIR:
        controls=(folder/(name+' controls.txt')).read_text().splitlines()
        assert not any(c.startswith(('poke ','kill','warp')) for c in controls)
    rows=[]
    for file in ['samples.csv','resumed.csv']:
        with (folder/file).open() as src:
            rows.extend({k:float(v) for k,v in row.items()} for row in csv.DictReader(src))
    for seat in ['host','guest']:
        assert all(r[seat+'_room']==r[seat+'_monsterRoom']==1 for r in rows)
        assert all(r[seat+'_runs']==int(seat=='host') for r in rows)
        assert all(a[seat+'_time']<b[seat+'_time'] for a,b in zip(rows,rows[1:]))
    host=[r['host_monsterHP'] for r in rows]
    guest=[r['guest_monsterHP'] for r in rows]
    assert host[0]==guest[0] and host[-1]>0
    assert min(r['guest_hp'] for r in rows)==0
    faint=next(i for i,r in enumerate(rows) if r['guest_hp']==0)
    assert any(r['guest_hp']==100 and r['guest_x']<0 and r['host_x']>20000 for r in rows[faint+1:])
    # Use first crossings, even when a packet batches several changes.
    # A guest threshold that was never reached cannot be used as a latency.
    lows=[]
    for hp in guest:lows.append(-min(-lows[-1],hp) if lows else -hp)
    delays=[]
    unresolved=0
    for i,hp in enumerate(host):
        if not i or hp>=host[i-1]:continue
        j=bisect_left(lows,-hp)
        if j==len(rows):unresolved+=1
        else:delays.append(rows[j]['guest_time']-rows[i]['host_time'])
    loss=int(host[0]-host[-1])
    result.update(hp_start=int(host[0]),host_hp_end=int(host[-1]),guest_hp_end=int(guest[-1]),
                  health_loss=loss,unattributed_loss=loss-result['confirmed_damage'],
                  guest_fainted_and_returned=True,quest_completed=False,observations=len(rows),
                  threshold_delay_s=describe(delays),unresolved_decreases=unresolved,
                  sample_gap_s=describe([b['host_time']-a['host_time'] for a,b in zip(rows,rows[1:])]))
    return result

def chart(traces):
    sent={}
    used=[]
    difference=[]
    delays=[]
    points=[]
    damage=[]
    after_handoff=0
    for side,lines in enumerate(traces):
        for row in lines:
            if '[field-track]' in row:
                parts=row.split()
                seq=int(parts[3])
                values=tuple(map(int, [parts[5], *parts[7:10]]))
                # Once the host leaves the field, the guest briefly owns
                # the defeated actor. Its sequence space starts over.
                if side==1 and parts[2]=='sent':
                    assert values[0]==0 and used and sent[used[-1]][1][0]==0
                    after_handoff+=1
                    continue
                if side==0:
                    assert parts[2]=='sent' and seq not in sent
                    sent[seq]=(stamp(row),values)
                else:
                    assert parts[2]=='used' and seq in sent and sent[seq][1]==values
                    used.append(seq)
                    delays.append((stamp(row)-sent[seq][0])*1000)
                    difference.append(math.dist(values[1:],list(map(int,parts[12:15]))))
            if side and '[field-anchor]' in row:
                fields=row.split()
                center=list(map(float,fields[4:7]))
                offset=list(map(float,fields[8:11]))
                assert math.dist(offset,[0,0,0])<4001
                points.append((int(fields[2]), [c+d for c,d in zip(center,offset)]))
            if side and '[damage] confirmed ' in row:
                damage.append(list(map(int,row.split()[7:10])))
    assert sent and used and points
    assert len(points)==len(damage)
    for (seq,projected),displayed in zip(points,damage):
        assert max(abs(a-b) for a,b in zip(projected,displayed))<.7, (seq,projected,displayed)
    return dict(owner_samples=len(sent),zero_hp_samples_after_handoff=after_handoff,chart_updates=len(used),chart_delivery_ms=describe(delays),
                marker_difference_from_native_in_game_units=describe(difference),
                locally_anchored_hits=len(damage))

def ending():
    result,traces=compare(EVIDENCE/'Local hunt')
    result.update(chart(traces))
    folder=EVIDENCE/'Local hunt'
    records=[json.loads(line) for line in (folder/'diagnostics.jsonl').read_text().splitlines()]
    hp={p:[r['health'] for r in records if r['phase']==p] for p in ['start','engaged','before_shorten','shortened']}
    assert hp['start']==hp['engaged']==[1340,1340]
    assert hp['before_shorten']==[1258,1258] and hp['shortened'][0]==32
    sent=[line for line in traces[0] if '[field-hit] sent ' in line]
    first=next(i for i,line in enumerate(traces[0]) if '[field-track]' in line and ' hp 32 ' in line)
    normal=[int(line.split()[-1]) for line in traces[0][:first] if '[field-hit] sent ' in line]
    assert len(normal)==42 and sum(normal)==hp['start'][0]-hp['before_shorten'][0]
    assert len(sent)==result['matching_hits']==result['locally_anchored_hits']
    for i,player in enumerate(PAIR):
        cmds=(folder/(player+' controls.txt')).read_text().splitlines()
        assert sum(c.startswith('poke ') for c in cmds)==4
        assert not any(c.startswith(('force','kill')) for c in cmds)
        assert any('monster -1 ' in line for line in traces[i])
        assert 'context: town' in '\n'.join(traces[i]).split('context: hunt')[-1]
        for screen in ['Objective','Paying' if i else 'Outcome','Together']:
            assert (folder/f'{screen}{i}.png').is_file()
    with (folder/'fight.csv').open() as f:
        rows=list(csv.DictReader(f))
    assert int(rows[-1]['monsterHP'])==0
    result.update(quest=10106,test_placement=True,controlled_finish=True,
                  health_readings=hp,unmodified_hits=len(normal),unmodified_damage=sum(normal),
                  finishing_hits=len(sent)-len(normal),finishing_damage=result['confirmed_damage']-sum(normal),
                  returned_to_hub=True,full_health_clear=False)
    return result

def archived_installations():
    """Match these older captures to the actual saved release, never a later build."""
    summary={}
    previous=ROOT/'before-relay'
    expected=json.loads((EVIDENCE/'Verification.json').read_text())['installed']
    for light,name,variant in [('Day','frontier','m01d'),('Night','frontier-night','m01n')]:
        folder=EVIDENCE/light
        stage=ROOT/name/'mods/Connected Frontier/romfs/nativeNX/arc/stage'/variant/'a01.arc'
        check=json.loads((folder/'Archive checks.json').read_text())
        scan=json.loads((folder/'Sightlines.json').read_text())
        assert 'verge' in scan['totals'] and 'lining_verge' in scan['totals']
        assert not any(scan['totals'].values()) and check['supported_ends']==36
        if (previous/(light+'.arc')).exists():stage=previous/(light+'.arc')
        with stage.open('rb') as f:
            assert hashlib.file_digest(f,'sha256').hexdigest()==check['sha256']==scan['sha256']
        module=previous/(light+'.dll')
        if not module.exists():module=ROOT/name/'engine_modules/CircularHUD/CircularHUD.dll'
        with module.open('rb') as f:
            hud=hashlib.file_digest(f,'sha256').hexdigest()
        summary[light]=dict(stage=check['sha256'],hud=hud,collision=check['map_sha256'])
        assert '[exit] code 0' in (folder/'Camera.txt').read_text()
    assert summary==expected
    assert summary['Day']['collision']==summary['Night']['collision']
    return summary


if __name__=='__main__':
    result=dict(installed=archived_installations(),baseline=baseline(),paired_hunt=ending())
    assert result==json.loads((EVIDENCE/'Verification.json').read_text())
    print(result['paired_hunt'])
