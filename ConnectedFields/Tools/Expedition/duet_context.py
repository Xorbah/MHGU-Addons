"""Join the archived Duet audit to exact local input and native monster draw frames."""
import csv
import json
from pathlib import Path
import sys

BASE = Path(__file__).resolve().parents[2]/'Review/Expedition/Duet'


def _frames(path,button):
    draws,commands = {},[]
    with path.open(encoding='utf-8-sig',errors='replace') as stream:
        for line in stream:
            if '[glide] ' in line:
                w = line.split()
                frame = int(w[2])
                assert frame not in draws
                draws[frame] = (float(w[3]),tuple(map(float,w[10:13])))
            elif f'[control] {button} ' in line:
                w = line.split()
                if w[4:6]==['at','frame']:
                    commands.append((int(w[6]),int(w[3]),w[0]))
    return draws,commands


def _ground(draw):
    # The bounded Area 1 patch from echo.h, not the entire numbered area.
    x,y,z = draw[1]
    return -2200<=x<=2300 and -425<=y<=-235 and -1000<=z<=1700


def _ms(seconds):
    return round(1000*seconds,3)


def check(folder=BASE,data=None):
    root = Path(folder)
    if data is None:
        data = json.loads((root/'Verification.json').read_text())
    live = root/'Live'
    host,hx = _frames(live/'HunterA.txt','X')
    guest,ga = _frames(live/'HunterB.txt','A')
    damage = data['damage']
    events = damage['stalls']['events']
    paid, = [c for c in damage['stalls']['confirmations'] if
             c['source']=='injected' and c['evidence_consistent'] and c['guest_received']]
    trial = {event['event']:event for event in events if event['attempt']==paid['attempt']}
    start,stop = trial['armed']['clock'],trial['confirmed']['clock']
    assert 0.5<trial['resumed']['clock']-start<stop-start
    paired,near = [],[]
    for summary in data['controls']:
        with (live/'HunterA'/summary['input']).open(newline='') as stream:
            rows = list(csv.DictReader(stream))
        selected = [(i,r) for i,r in enumerate(rows,2) if 'X ' in r['host'] and 'A ' in r['guest']]
        assert len(rows)==summary['rows'] and len(selected)==summary['same_sample_requests']
        for i,r in selected:
            frames = [int(r[key+'_frame']) for key in ('host','guest')]
            a,b = host[frames[0]],guest[frames[1]]
            times = [a[0],b[0]]
            record = dict(file=summary['input'],line=i,frames=frames,skew_ms=_ms(abs(a[0]-b[0])),
                          both_in_patch=_ground(a) and _ground(b))
            paired.append(record)
            if min(times)>=start-.1 and max(times)<=stop:
                near.append(dict(record,from_arm_ms=[_ms(t-start) for t in times],
                                 from_confirmation_ms=[_ms(t-stop) for t in times],
                                 both_during=min(times)>=start))
    ground = [r for r in paired if r['both_in_patch']]
    hits = []
    for p in damage['overlap']['pairs']:
        if not p['corroborated'] or abs(p['host_difference_ms'])>100:
            continue
        a,b = host[p['host_contact']['frame']],guest[p['guest_contact']['frame']]
        hits.append(dict(melee=p['melee'],report=p['report'],host_xyz=a[1],guest_xyz=b[1],
                         both_in_patch=_ground(a) and _ground(b)))
    assert len(hits)==damage['overlap']['corroborated_pairs']

    def requests(draws,commands):
        for frame,length,stamp in commands:
            if frame not in draws or frame+length not in draws:
                continue
            first,last = draws[frame][0],draws[frame+length][0]
            if max(first,start)<min(last,stop):
                assert all(f in draws for f in range(frame,frame+length+1))
                yield dict(logged=stamp,frame=frame,length=length,
                           from_arm_ms=[_ms(first-start),_ms(last-start)])
    x,a = list(requests(host,hx)),list(requests(guest,ga))
    windows = []
    for blade in x:
        for shot in a:
            u,v = blade['from_arm_ms'],shot['from_arm_ms']
            lo,hi = max(0,u[0],v[0]),min(_ms(stop-start),u[1],v[1])
            if lo<hi:
                windows.append(dict(host_frame=blade['frame'],guest_frame=shot['frame'],
                                    from_arm_ms=[lo,hi],estimated_ms=round(hi-lo,3)))
    return dict(scope='Return CSV rows pair host X and guest A requests. Each frame maps to its '
                'own client draw. Estimated control windows run from scheduled start to the '
                'exclusive end frame. These are requests, not proof of contact or held inputs. '
                'The patch uses echo_ground monster coordinates, not the entire area.',
                stall=dict(source=paid['source'],sequence=paid['sequence'],amount=paid['amount'],
                           arm=trial['armed']['time'],confirm=trial['confirmed']['time'],
                           resumed_ms=_ms(trial['resumed']['clock']-start),confirmed_ms=_ms(stop-start),
                           paired_rows_from_100ms_before_arm=near,host_X=x,guest_A=a,
                           estimated_common_windows=windows),
                paired_request_rows=len(paired),both_in_patch=len(ground),
                patch_rows_within_50ms=sum(r['skew_ms']<=50 for r in ground),patch_rows=ground,
                corroborated_pairs=len(hits),corroborated_in_patch=sum(p['both_in_patch'] for p in hits),
                contact_draws=hits)


if __name__=='__main__':
    print(json.dumps(check(*sys.argv[1:]),indent=2))
