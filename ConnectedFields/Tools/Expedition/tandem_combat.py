"""Read-only combat context for one archived Tandem hunt."""
import csv
import json
from pathlib import Path
import re
import sys

from drift_metrics import FRAME, _delta, _ms
from duet_damage import audit
from tandem_end import post_clear_marker
from settle_finish import EVENT, STAMP, TRACK, _lines, _native

WINDOW = 250
COMMAND = re.compile(r'\[control\] (\S+) (\d+) at frame (\d+)$')


def _scan(path,seat):
    frames,draws,contacts,commands,movement = {},{},[],[],[]
    tracks,packets,starts = {},{},[]
    pending = retry = None
    for line in _lines(path):
        if not STAMP.match(line):
            continue
        ts = line[:14]
        if '[glide] ' in line:
            w = line.split()
            draws[int(w[2])] = (ts,tuple(map(float,w[10:13])))
            retry = None
        elif '[control]' in line:
            m = FRAME.search(line)
            if m:
                frames[int(m[1])] = ts
            elif (m:=COMMAND.search(line)):
                commands.append(dict(seat=seat,time=ts,button=m[1],length=int(m[2]),frame=int(m[3])))
        elif '[duet-contact]' in line:
            w = line.split()
            if int(w[7])>0:
                contacts.append(dict(seat=seat,time=ts,frame=int(w[3]),shot=bool(int(w[5])),
                                     amount=int(w[7]),target=w[9],hp=int(w[11])))
        elif seat=='host':
            if '[field-track] sent ' in line:
                if (m:=TRACK.search(line)):
                    tracks[int(m[2])] = (ts,int(m[3]))
            elif (m:=EVENT.search(line)) and m[2]=='sent':
                pending = dict(seq=int(m[3]),type=m[1],amount=int(m[4]),time=ts)
                packets[pending['seq']] = pending
            elif '[damage]' in line and pending:
                w = line.split()
                if (int(w[3])==pending['amount'] and 0<=_delta(_ms(ts),_ms(pending['time']))<=10
                    and (pending['type']=='loss')==(w[2]=='unassigned')):
                    pending.update(kind=w[2],target=w[5])
                pending = None
        elif '[echo-start]' in line:
            starts.append(int(line.split()[2]))
        elif '[ground-echo]' in line:
            w = line.split()
            movement.append(dict(kind='ground_echo',time=ts,serial=int(w[2]),gap=float(w[4]),
                                 hp=int(w[6]),age_ms=round(1000*float(w[8]),3),
                                 xyz=list(map(float,w[10:13])),prior_start=int(w[2])-1 in starts))
        elif '[flight-retry]' in line:
            w = line.split()
            retry = dict(kind='flight_retry',time=ts,serial=int(w[2]),wait_ms=round(1000*float(w[4]),3),
                         changed=bool(int(w[6])),newer_air_before_draw=[])
            movement.append(retry)
        elif retry and '[migration] air ' in line:
            serial = int(line.split()[3])
            if serial>retry['serial']:
                retry['newer_air_before_draw'].append(serial)
    for c in commands:
        c['scheduled_draw'] = draws.get(c['frame'],(None,))[0]
    return dict(frames=frames,draws=draws,contacts=contacts,commands=commands,
                movement=movement,tracks=tracks,packets=packets,starts=starts)


def _near(items,stamp):
    rows = []
    for item in items:
        when = item.get('scheduled_draw') or item['time']
        dt = _delta(_ms(when),_ms(stamp))
        if abs(dt)<=WINDOW:
            rows.append(dict(item,offset_ms=dt,within_100ms=abs(dt)<=100))
    return sorted(rows,key=lambda r:r['offset_ms'])


def _patch(draw):
    x,y,z = draw[1]
    return -2200<=x<=2300 and -425<=y<=-235 and -1000<=z<=1700


def _requests(folder,seats):
    sessions,requests = [],[]
    logs = folder/'HunterA'
    for path in sorted([*logs.glob('First[0-9]*.csv'),*logs.glob('Return*.csv')]):
        with path.open(encoding='utf-8-sig',newline='') as stream:
            rows = list(csv.DictReader(stream))
        counts = dict(file=path.name,rows=len(rows),host_X=0,guest_A=0,both=0,
                      both_in_patch=0,missing_paired_draw=0,paired_within_100ms=0)
        for line,r in enumerate(rows,2):
            buttons = ['X ' in r['host'],'A ' in r['guest']]
            counts['host_X'] += buttons[0]
            counts['guest_A'] += buttons[1]
            draws = [s['draws'].get(int(r[name+'_frame'])) for s,name in zip(seats,('host','guest'))]
            if all(buttons):
                counts['both'] += 1
                if all(draws):
                    counts['both_in_patch'] += all(_patch(d) for d in draws)
                    counts['paired_within_100ms'] += abs(_delta(_ms(draws[0][0]),_ms(draws[1][0])))<=100
                else:
                    counts['missing_paired_draw'] += 1
            for name,requested,draw in zip(('host','guest'),buttons,draws):
                if requested and draw:
                    requests.append(dict(time=draw[0],file=path.name,line=line,seat=name,
                                         command=r[name],paired_row=all(buttons)))
        sessions.append(counts)
    return sessions,requests


def _actions(path,seats,events):
    for e in events:
        e['action_sample'] = None
    if not path.is_file():
        return None
    count = 0
    with path.open(encoding='utf-8-sig',newline='') as stream:
        for i,r in enumerate(csv.DictReader(stream),2):
            count += 1
            if not events:
                continue
            times = [s['frames'].get(int(r[name+'_frame'])) for s,name in zip(seats,('host','guest'))]
            if not all(times):
                continue
            for e in events:
                offsets = [_delta(_ms(t),_ms(e['time'])) for t in times]
                error = max(map(abs,offsets))
                if error<=WINDOW and (not e['action_sample'] or error<e['action_sample']['max_offset_ms']):
                    e['action_sample'] = dict(line=i,max_offset_ms=error,offsets_ms=offsets,
                        actions=[int(r['host_act']),int(r['guest_act'])],flight=r['flight'],event=r['event'])
    return count


def _same_frame_finish(hunt,host,native,zero):
    """Confirm a last melee hit followed by one unchanged HP publication within its draw."""
    health = hunt['health']
    tracks,packets = host['tracks'],host['packets']
    reset = hunt.get('post_clear_marker')
    reset_only = reset and hunt['issues']==[
        f"follower invalid or repeated [field-track] at line {reset['line']}"]
    if (health['reconciled'] or health['finisher'] or (hunt['issues'] and not reset_only)
        or health['marker_conflicts']
        or health['missing'] or health['wrong'] or health['recaps'] or not health['owner_sequence_complete']
        or not packets or health['damage']!=health['guest_total'] or health['end']!=0 or health['marker_end']!=0
        or not all(i in tracks for i in (zero-2,zero-1,zero))
        or any(hp for n,(_,hp) in tracks.items() if n>=zero)):
        return None
    seq = max(packets)
    event = packets[seq]
    matched = hunt['overlap']['melee_contacts']
    if (seq!=health['owner_events'] or seq!=health['received'] or event.get('kind')!='melee'
        or event['type']!='hit' or seq in hunt['unverified_displays']+matched['ambiguous']+matched['unmatched']):
        return None
    before,hp = tracks[zero-2]
    after,still = tracks[zero-1]
    t = _ms(event['time'])
    excess = event['amount']-hp
    if not (0<hp==still<event['amount'] and 0<=_delta(t,_ms(before))<=100
            and 0<_delta(_ms(after),t)<=10 and 0<_delta(_ms(tracks[zero][0]),_ms(after))<=100
            and _delta(_ms(tracks[zero][0]),t)<=100
            and health['damage']-event['amount']==health['start']-hp
            and health['observed_hp_loss']==health['damage']-excess):
        return None
    close = [c for c in host['contacts'] if -10<=_delta(_ms(c['time']),t)<=_delta(_ms(tracks[zero][0]),t)]
    if len(close)!=1:
        return None
    c = close[0]
    frame = c['frame']
    if (c['shot'] or c['hp']!=hp or c['amount']!=event['amount'] or c['target']!=event['target']
        or _delta(t,_ms(c['time']))<0 or frame not in host['draws'] or frame-1 not in host['draws']):
        return None
    left,right = (_ms(host['draws'][i][0]) for i in (frame-1,frame))
    split = native['first_split'] or native['first_joint_zero']
    if not (0<_delta(_ms(c['time']),left) and 0<=_delta(right,_ms(after))
            and 0<_delta(_ms(tracks[zero][0]),right) and split and split['frames'][0]>frame
            and split['hp'][0]==0):
        return None
    return dict(event=seq,hit_time=event['time'],frame=frame,full_hit=event['amount'],
                remaining=hp,effective=hp,excess=excess,zero_marker=zero,
                time_to_zero_ms=_delta(_ms(tracks[zero][0]),t),unchanged_marker=zero-1,
                previous_marker=zero-2,unchanged_after_ms=_delta(_ms(after),t),
                frame_end=host['draws'][frame][0],source='host_melee')


def _finish(hunt,native,host):
    health = hunt['health']
    tracks,packets = host['tracks'],host['packets']
    zero = next((n for n,(_,hp) in tracks.items() if hp==0),None)
    last = native['last_exclusive']
    joint = bool(native['first_joint_zero'] and last and last['hp']==[0,0] and
                 not native['positive_after_zero'] and not native['invalid_before_zero'] and
                 not native['live_role_change_after_zero'])
    terminal = bool(zero and health['end']==0 and health['start'] and
                    all(hp==0 for n,(_,hp) in tracks.items() if n>=zero))
    final = packets.get(max(packets,default=0))
    evidence = None
    if (terminal and joint and health['reconciled'] and final and zero-1 in tracks and
        final['seq'] not in hunt['unverified_displays'] and final['type']=='hit'):
        before,remaining = tracks[zero-1]
        t = _ms(final['time'])
        if (remaining>0 and remaining==final['amount']-health['overkill'] and
            health['damage']-final['amount']==health['start']-remaining and
            0<=_delta(t,_ms(before))<=100 and 0<=_delta(_ms(tracks[zero][0]),t)<=100):
            source = None
            if final.get('kind')=='report':
                matches = [r for r in hunt['attribution']['reports'] if
                           r['seq']==final['seq'] and r['evidence'] in ('shot','nonshot')]
                if len(matches)==1:
                    source = 'guest_'+matches[0]['evidence']
            elif final.get('kind')=='melee':
                matches = [r for r in host['contacts'] if not r['shot'] and
                           r['target']==final['target'] and r['amount']==final['amount'] and
                           0<=_delta(t,_ms(r['time']))<=10]
                local = hunt['overlap']['melee_contacts']
                if len(matches)==1 and final['seq'] not in local['ambiguous']+local['unmatched']:
                    source = 'host_melee'
            evidence = dict(final,effective=remaining,excess=health['overkill'],source=source)
    extra = _same_frame_finish(hunt,host,native,zero) if terminal and joint and not evidence else None
    if extra:
        evidence = dict(final,effective=extra['effective'],excess=extra['excess'],source=extra['source'])
    balance = dict(strict_reconciled=health['reconciled'],same_frame_proof=extra,
                   reconciled=bool(health['reconciled'] or extra),raw=health['damage'],
                   overkill=extra['excess'] if extra else health['overkill'])
    balance['effective'] = balance['raw']-balance['overkill']
    return dict(balance=balance,native_joint_zero=joint,owner_terminal_zero=terminal,owner_first_zero_serial=zero,
                owner_first_zero_time=tracks[zero][0] if zero else None,
                paired_kill_evidence=bool(terminal and joint and balance['reconciled'] and
                    all(hunt[s]['ready'] and hunt[s]['two_hunters'] for s in ('host','guest'))),
                last_number=final,terminal_credit=evidence,
                attributed_finisher=evidence if evidence and evidence['source'] else None,native=native)


def analyze(folder):
    folder = Path(folder)
    damage = audit(folder)
    h,g = seats = [_scan(folder/(n+'.txt'),role) for n,role in (('HunterA','host'),('HunterB','guest'))]
    native = _native(folder/'observations.csv',[s['frames'] for s in seats])
    damage['post_clear_marker'] = post_clear_marker(folder/'HunterB.txt',native)
    sessions,requests = _requests(folder,seats)
    events = g['movement']
    action_rows = _actions(folder/'actions.csv',seats,events)
    for e in events:
        t = e['time']
        e['positive_contacts'] = _near(h['contacts']+g['contacts'],t)
        e['owner_numbers'] = _near(h['packets'].values(),t)
        e['controls'] = _near(h['commands']+g['commands'],t)
        e['attack_requests'] = _near(requests,t)
    overlap = damage['overlap']
    patch = []
    for pair in overlap['pairs']:
        if pair['corroborated']:
            draws = [s['draws'].get(pair[who+'_contact']['frame']) for s,who in zip(seats,('host','guest'))]
            patch.append(dict(melee=pair['melee'],report=pair['report'],
                              both_in_patch=all(_patch(d) for d in draws) if all(draws) else None))
    return dict(scope='One archived pair. Only explicit guest ground-echo commits and flight-retry '
                'lines qualify. A retry need not change position. Signed offsets use the shared '
                'log clock, positive after event. Control timing uses scheduled draws when available, '
                'otherwise the command log. First and Return rows refer to sample frames. Neither a command '
                'nor a nearby collision proves causation. The Area 1 patch follows echo_ground. '
                'Joint monster death is separate from reward screens or quest completion.',
                nearby_ms=WINDOW,damage=damage,finish=_finish(damage,native,h),
                controls=sessions,action_rows=action_rows,overlap_patch=patch,
                echo_starts=g['starts'],ground_echo=[e for e in events if e['kind']=='ground_echo'],
                flight_retry=[e for e in events if e['kind']=='flight_retry'])


if __name__=='__main__':
    print(json.dumps(analyze(sys.argv[1]),indent=2,allow_nan=False))
