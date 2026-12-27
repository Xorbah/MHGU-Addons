"""Distinguish the new live combat sample from the previous complete hunt and replay."""
from pathlib import Path
import csv
import math
import json
import re
from collections import Counter
from verify_followup import seconds

BASE=Path(__file__).resolve().parents[2]/'Review/Expedition/Refinement'


def read(path):
    return json.loads(path.read_text())


def check_png(filename):
    data=filename.read_bytes()
    assert data.startswith(b'\x89PNG\r\n\x1a\n'),filename
    assert data.endswith(bytes.fromhex('49454e44ae426082')),filename


def packets(lines,verb):
    data={}
    for line in lines:
        if not re.search(r'\[field-(hit|loss)\] '+verb+' ',line):continue
        words=line.split()
        seq=int(words[3])
        assert seq not in data
        data[seq]=(words[1],int(words[5]),seconds(line))
    return data


def session(folder):
    host,guest=[(folder/(name+'.txt')).read_text().splitlines() for name in ('HunterA','HunterB')]
    for i,lines in enumerate((host,guest)):
        assert any('quest 10106, 2 hunter(s): monster 0,' in line for line in lines)
        assert any('[exit] code 0' in line for line in lines)
        controls=(folder/('HunterB' if i else 'HunterA')/'input.txt').read_text()
        assert not re.search(r'\b(poke|kill|warp|force|summon)\b',controls,re.I)
    for seat in ('HunterA','HunterB'):
        for i in (1,2):check_png(folder/seat/f'Loss{i}.png')
    sent=packets(host,'sent')
    received=packets(guest,'received')
    assert sent and set(received)<=set(sent)
    assert all(received[k][:2]==sent[k][:2] for k in received)
    first,last=min(a[2] for a in sent.values()),max(a[2] for a in sent.values())
    for lines in (host,guest):
        assert not any(first<=seconds(l)<=last and '[ldn]' in l and ('disconnected' in l or ' left ' in l)
                       for l in lines if l.startswith('[') and re.match(r'^\[\d\d:',l))
    def labels(lines):
        # Only the matched large actor is eligible for a neutral event.
        # Other wildlife still produces ordinary, local-only HUD callbacks.
        targets={l.split()[5] for l in lines if '[damage] unassigned ' in l}
        assert len(targets)==1
        return [(l.split()[2],int(l.split()[3]),int(l.split()[-1])) for l in lines
                if '[damage] ' in l and ' tone ' in l and l.split()[5] in targets
                and first-.1<=seconds(l)<=last+1.]
    for lines,events in ((host,sent),(guest,received)):
        labelled=labels(lines)
        assert Counter((n,tone==3) for _,n,tone in labelled)==Counter((amount,tag=='[field-loss]')
                 for tag,amount,_ in events.values())
        assert all((kind=='unassigned')==(tone==3) for kind,_,tone in labelled)
    windows=[]
    active=False
    for line in guest:
        if '[emsync] slot 1, area 0,' in line and active:
            windows.append([seconds(line),math.inf])
            active=False
        if '[emsync] slot 1, area 1,' in line:
            if windows and windows[-1][1]==math.inf:windows[-1][1]=seconds(line)
            active=True
    absent=set(sent)-set(received)
    hidden={k for k,(_,_,at) in sent.items() if any(lo<=at<hi for lo,hi in windows)}
    assert absent==hidden,(absent,hidden)
    assert all(tag=='[field-hit]' for k,(tag,_,_) in sent.items() if k in absent)
    assert any('[replica] reacquired ' in line and seconds(line)>windows[-1][1] for line in guest)
    samples=[int(l.split()[5]) for l in host if '[field-track] sent ' in l]
    seen=[int(l.split()[5]) for l in guest if '[field-track] used ' in l]
    assert samples and seen
    counted=sum(n for tag,n,_ in sent.values() if tag=='[field-hit]')
    residual=sum(n for tag,n,_ in sent.values() if tag=='[field-loss]')
    with (folder/'observations.csv').open() as f:
        rows=list(csv.DictReader(f))
    assert rows and all(r['host_room']==r['guest_room']=='1' for r in rows)
    assert all(r['host_runs']=='1' and r['guest_runs']=='0' for r in rows)
    assert any(r['host_monsterHP']==r['guest_monsterHP']==str(samples[0]) for r in rows)
    assert samples[-1]==seen[-1] and samples[0]-samples[-1]==counted+residual
    # Concurrent frame observations include loading stalls. Bound the timing
    # uncertainty and keep the separate actor positions, not the chart marker.
    distances=[]
    for r in rows:
        if max(float(r[q+'_interval']) for q in ('host','guest'))>.1:continue
        if abs(float(r['host_time'])-float(r['guest_time']))>.05:continue
        if int(r['host_monsterHP'])==samples[0]:continue
        distances.append(math.dist(*[[float(r[q+'_m'+axis]) for axis in 'xyz'] for q in ('host','guest')]))
    from verify_followup import quantiles
    return dict(scope='Live two-client same-PC combat sample, local correction on, no quest clear claimed',
                starting_hp=samples[0],owner_last_hp=samples[-1],guest_last_marker_hp=seen[-1],
                owner_numbers=len(sent),guest_numbers=len(received),missing_sequences=sorted(set(sent)-set(received)),
                hunter_damage=counted,unassigned_damage=residual,
                guest_reload_seconds=[round(hi-lo,3) for lo,hi in windows],
                labels_during_reload=len(hidden),missed_outside_reload=len(absent-hidden),
                sampled_separation_game_units=quantiles(distances),measured_combat_samples=len(distances),
                remaining_difference=samples[0]-samples[-1]-counted-residual,
                kinds=dict(Counter(k for k,_,_ in labels(host))),observations=len(rows),
                neutral_sequences=[seq for seq,(tag,_,_) in sent.items() if tag=='[field-loss]'])


def survey():
    records=read(BASE/'Map survey.json')
    assert len(records)==27 and len({r['stage'] for r in records})==27
    missing=[]
    for row in records:
        gates=row['gates']
        assert len(gates)==len({(g['origin'],g['index']) for g in gates})==row['gate_check']['gates']
        missing.extend([[row['stage'],*item] for item in row['arrival_missing']])
    assert missing==[['m16',1,0,0,0],['m22',6,4,1,1]]
    return dict(stages=len(records),gates=sum(len(r['gates']) for r in records),
                unique_arrivals=sum(r['gate_check']['unique_arrivals'] for r in records),
                reciprocal_pairs=sum(r['gate_check']['reciprocal_pairs'] for r in records),
                missing_arrivals=missing)


def camera():
    result={}
    for name in ('Day','Night'):
        folder=BASE/name
        checks=read(folder/'Archive checks.json')
        scan=read(folder/'Sightlines.json')
        soil=read(folder/'Soil.json')
        assert checks['sha256']==scan['sha256']==soil['sha256']
        assert not any(scan['totals'].values()) and not checks['camera_corridor_intrusions']
        assert checks['supported_ends']==36 and not checks['raised_floor_hits']
        assert all(not row['unsupported'] for row in soil['patches'])
        log=(folder/'Camera.txt').read_text()
        assert '[exit] code 0' in log and 'context: hunt' in log
        for shot in ('Entrance','Midpass','Runout','Area2','Fork','North','Return'):
            check_png(folder/(shot+'.png'))
            assert 'shots/'+shot+'.png' in log
        result[name]=dict(art=checks['sha256'],collision=checks['map_sha256'],soil=soil['patches'])
    assert result['Day']['collision']==result['Night']['collision']
    return result


if __name__=='__main__':
    report=dict(camera=camera(),maps=survey(),replay=read(BASE/'Damage.json'),live=session(BASE/'Local'))
    assert report['replay']['total']==1400 and report['replay']['unassigned']==11
    (BASE/'Verification.json').write_text(json.dumps(report,indent=2)+'\n')
    print(report['live'])
