"""Audit the installed art separately from the isolated combat and recovery trial."""
import csv
import json
import math
import re
from pathlib import Path
from verify_followup import seconds, quantiles
from verify_refinement import packets, read, check_png

BASE=Path(__file__).resolve().parents[2]/'Review/Expedition/Return'


def field_trial(folder):
    traces=[(folder/(seat+'.txt')).read_text().splitlines() for seat in ('HunterA','HunterB')]
    for seat,lines in zip(('HunterA','HunterB'),traces):
        assert any('quest 10106, 2 hunter(s): monster 0,' in l for l in lines)
        assert any('[exit] code 0' in l for l in lines)
        controls=(folder/seat/'input.txt').read_text()
        assert not re.search(r'\b(poke|warp|summon|kill|force)\b',controls,re.I)
    host,guest=traces
    sent,seen=packets(host,'sent'),packets(guest,'received')
    assert sent and set(seen)<=set(sent) and all(seen[k][:2]==sent[k][:2] for k in seen)
    assert sorted(sent)==list(range(1,len(sent)+1))
    active=False
    reloads=[]
    for l in guest:
        if '[emsync] slot 1, area 0,' in l and active:
            reloads.append([seconds(l),None])
            active=False
        if '[emsync] slot 1, area 1,' in l:
            if reloads and reloads[-1][1] is None:reloads[-1][1]=seconds(l)
            active=True
    assert all(b is not None for a,b in reloads)
    # Entering the loading screen precedes the network's room-0 notice.
    # Identify the screen change that actually contains that notice.
    prompts=[]
    start=None
    for line in guest:
        if '[prompts] context: menus' in line:start=seconds(line)
        elif '[prompts] context: hunt' in line and start is not None:
            if any(start<=a<=seconds(line) for a,b in reloads):
                prompts.append((start,seconds(line)))
            start=None
    missed=sorted(set(sent)-set(seen))
    due=set(missed)
    cards=[]
    for line in guest:
        if '[field-recap]' not in line:continue
        m=re.search(r'through (\d+) count (\d+) total (\d+) values (\d+) (\d+) (\d+) (\d+)',line)
        upto,count,total,*values=map(int,m.groups())
        ids=sorted(k for k in due if k<=upto)
        assert count==len(ids) and sum(sent[k][1] for k in ids)==total,(line,ids)
        if count<=4 and all(sent[k][1]<65536 for k in ids) and upto-ids[0]<12:
            assert values[:count]==[sent[k][1] for k in ids]
        due.difference_update(ids)
        cards.append(dict(through=upto,events=ids,amounts=[sent[k][1] for k in ids],total=total))
    times=[seconds(l) for l in host if '[field-track] sent ' in l]
    hp=[int(l.split()[5]) for l in host if '[field-track] sent ' in l]
    marker=[int(l.split()[5]) for l in guest if '[field-track] used ' in l]
    assert times and marker and hp[-1]==marker[-1] and not due
    assert len(cards)==len(list((folder/'HunterB').glob('Recap*.png')))
    for image in (folder/'HunterB').glob('Recap*.png'):check_png(image)
    assert sum(sent[k][1] for k in sent if sent[k][0]=='[field-hit]')==hp[0]-hp[-1]
    assert not any(('[ldn]' in line and ('disconnected' in line or ' left ' in line)
                    and times[0]<=seconds(line)<times[-1]-.5) for lines in traces for line in lines)
    with (folder/'observations.csv').open() as fp:samples=list(csv.DictReader(fp))
    assert samples and all(r['host_room']==r['guest_room']=='1' for r in samples)
    assert all(r['host_runs']=='1' and r['guest_runs']=='0' for r in samples)
    def position(row,seat):
        return [float(row[seat+'_m'+axis]) for axis in 'xyz']
    distances=[]
    for row in samples:
        if max(float(row[s+'_interval']) for s in ('host','guest'))>.1:continue
        if abs(float(row['host_time'])-float(row['guest_time']))>.05:continue
        if int(row['host_monsterHP'])==hp[0]:continue
        distances.append(math.dist(position(row,'host'),position(row,'guest')))
    assert distances
    steps=[]
    for line in guest:
        if '[replica]' not in line or ' gap ' not in line:continue
        before,after=map(float,re.search(r'gap ([\d.]+) to ([\d.]+)',line).groups())
        assert -.11<=before-after<=160.11,line
        if '[replica] bridge ' in line:steps.append(before-after)
    amount=sum(s[1] for s in sent.values())
    recovered=sum(card['total'] for card in cards)
    paid=sum(s[1] for s in seen.values())+recovered
    return dict(scope='Night 10106 on two isolated clients on this PC with local correction. Partial combat trial.',
                starting_hp=hp[0],owner_last_hp=hp[-1],guest_last_marker_hp=marker[-1],
                host_damage=amount,guest_accounted=paid,owner_events=len(sent),guest_live=len(seen),
                unassigned=sum(v[1] for v in sent.values() if v[0]=='[field-loss]'),
                difference=hp[0]-hp[-1]-amount,reloads=[round(b-a,3) for a,b in reloads],
                hud_interruptions=[round(b-a,3) for a,b in prompts],
                missing_live=missed,during_room_change=[k for k in missed if any(a<=sent[k][2]<b for a,b in reloads)],
                during_hud_interruption=[k for k in missed if any(a<=sent[k][2]<b for a,b in prompts)],
                recaps=cards,unaccounted=sorted(due),recovery_steps=len(steps),
                max_recovery_step=round(max(steps,default=0),2),
                reacquisitions=sum('[replica] reacquired ' in l for l in guest),
                sampled_separation_game_units=quantiles(distances),measured_combat_samples=len(distances),
                observations=len(samples))


def checks():
    result={}
    for name in ('Day','Night'):
        folder=BASE/name
        scan=read(folder/'Sightlines.json')
        checks=read(folder/'Archive checks.json')
        soil=read(folder/'Soil.json')
        assert checks['sha256']==scan['sha256']==soil['sha256']
        assert checks['map_sha256']==read(BASE.parent/'Refinement/Installed.json')[name]['collision']
        assert not any(scan['totals'].values()) and not checks['camera_corridor_intrusions']
        assert checks['supported_ends']==36 and not checks['raised_floor_hits']
        assert len(scan['outcrops'])==2 and sum(g['closed_rocks'] for g in scan['outcrops'])==5
        assert not any(r['open_edges'] or r['intrusions'] for r in scan['outcrops'])
        log=(folder/'Camera.txt').read_text()
        assert '[exit] code 0' in log and 'context: hunt' in log
        for shot in ('Entrance','Midpass','Runout','Area2','Fork','North','Return'):
            check_png(folder/(shot+'.png'))
            assert 'shots/'+shot+'.png' in log
        result[name]=dict(art=checks['sha256'],collision=checks['map_sha256'],rocks=scan['outcrops'])
    return result


def released():
    final=BASE/'Final'
    installed=read(BASE/'Installed.json')
    module=read(final/'Build.json')
    assert all(module[k]==installed['Night'][k] for k in ('shader','hud','stage'))
    lines=(final/'Camera.txt').read_text()
    assert 'CircularHUD: loaded (Circular HUD)' in lines and 'context: hunt' in lines and '[exit] code 0' in lines
    for k in ('North','Entrance','Return'):
        check_png(final/(k+'.png'))
        assert 'saved shots/'+k+'.png' in lines
    for variant in ('Day','Night'):
        assert read(BASE/variant/'Archive checks.json')['sha256']==installed[variant]['stage']
    trial=read(BASE/'Local/Build.json')
    assert trial['hud']!=module['hud'] and trial['shader']==module['shader']
    assert trial['collision']==installed['Night']['collision']
    timing=read(BASE/'Timing.json')
    assert timing==read(BASE/'WslTiming.json')
    assert timing['confirmed_damage']==timing['net_hp_change']==289 and not timing['replayed_extra_damage']
    return dict(final_camera=module,post_trial_replay=timing)


if __name__=='__main__':
    result=dict(camera=checks(),live=field_trial(BASE/'Local'),
                previous=read(BASE.parent/'Refinement/Verification.json')['live'])
    result.update(released())
    assert result['live']['during_hud_interruption']==[53,54]
    assert result['live']['difference']==-1 and result['live']['unassigned']==1
    (BASE/'Verification.json').write_text(json.dumps(result,indent=2)+'\n')
    print(result['live'])
