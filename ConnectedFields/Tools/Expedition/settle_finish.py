"""Read-only end-of-hunt evidence for one archived, two-seat quest 10106."""
import argparse
import csv
import json
import math
from pathlib import Path
import re
import zlib

from drift_metrics import FRAME, _delta, _ms

SEATS = ('HunterA','HunterB')
SHOTS = ('Objective','Stamp','Results','Regroup')
STAMP = re.compile(r'^\[\d\d:\d\d:\d\d\.\d{3}\]')
TRACK = re.compile(r'\[field-track\] (sent|used) (\d+) hp (\d+) ')
EVENT = re.compile(r'\[field-(hit|loss)\] (sent|received) (\d+) amount (\d+)')
RECAP = re.compile(r'\[field-recap\] through (\d+) count (\d+) total (\d+)')
LAND = re.compile(r'\[migration\] landing (\d+) ')
DISCONNECT = re.compile(r'\[ldn\].*\b(?:disconnected|disconnecting|left|connection lost|timed out)\b',re.I)


def _lines(path):
    if path.is_file():
        with path.open(encoding='utf-8-sig',errors='replace') as stream:
            yield from stream


def _png(path):
    """Validate PNG framing and chunk checksums. Content needs visual review."""
    if not path.is_file():
        return 'missing'
    data = path.read_bytes()
    if not data.startswith(b'\x89PNG\r\n\x1a\n'):
        return 'invalid'
    offset = 8
    pixels = False
    while offset+12<=len(data):
        size = int.from_bytes(data[offset:offset+4],'big')
        kind = data[offset+4:offset+8]
        stop = offset+8+size
        if stop+4>len(data) or zlib.crc32(data[offset+4:stop])!=int.from_bytes(data[stop:stop+4],'big'):
            break
        if offset==8 and (kind!=b'IHDR' or size!=13):
            break
        if kind==b'IDAT' and size:
            pixels = True
        offset = stop+4
        if kind==b'IEND':
            return 'present' if not size and pixels and offset==len(data) else 'invalid'
    return 'invalid'


def _log(folder, slot, conflicts):
    name = SEATS[slot]
    path = folder/(name+'.txt')
    quest = town = regroup = exit_code = None
    role = 'publisher' if slot==0 else 'follower'
    ready = injected = False
    tracks, frames, events, recaps, landings, losses = {}, {}, {}, [], [], []
    other_role = []
    for line in _lines(path):
        if not STAMP.match(line):
            continue
        stamp = line[:14]
        if 'quest 10106, 2 hunter(s): monster 0,' in line:
            if quest and tracks:
                conflicts.append(name+' repeated quest start')
            quest = stamp
        if '[replica] '+role+' ready' in line:
            ready = True
        if '[test-delay]' in line:
            injected = True
        if quest and DISCONNECT.search(line):
            losses.append(line.strip())
        if quest and 'context: town' in line and tracks:
            town = stamp
        if town and f'[emsync] slot {slot}, area 0, 2 player(s) here' in line:
            regroup = stamp
        if '[exit] code ' in line:
            exit_code = line.split('[exit] code ',1)[1].split()[0]
        if '[control] frame ' in line:
            m = FRAME.search(line)
            if m:
                frames[int(m[1])] = stamp
        elif '[field-track]' in line:
            m = TRACK.search(line)
            if not m:
                conflicts.append(name+' malformed tracking event')
                continue
            serial = int(m[2])
            if m[1]!=('sent','used')[slot]:
                other_role.append(dict(time=stamp,serial=serial,role=m[1]))
            elif serial in tracks:
                conflicts.append(f'{name} repeated marker {serial}')
            else:
                tracks[serial] = (stamp,int(m[3]))
        elif '[field-hit]' in line or '[field-loss]' in line:
            m = EVENT.search(line)
            if not m:
                conflicts.append(name+' malformed damage event')
                continue
            serial = int(m[3])
            if m[2]!=('sent','received')[slot]:
                other_role.append(dict(time=stamp,serial=serial,role=m[2]))
            elif serial in events or not int(m[4]):
                conflicts.append(f'{name} invalid or repeated damage event {serial}')
            else:
                events[serial] = (m[1],int(m[4]))
        elif '[field-recap]' in line:
            m = RECAP.search(line)
            if not m or slot!=1:
                conflicts.append(name+' invalid recap')
            else:
                recaps.append(tuple(map(int,m.groups())))
        elif '[migration] landing ' in line:
            m = LAND.search(line)
            if m:
                landings.append(dict(time=stamp,serial=int(m[1])))
    controls = folder/name/'input.txt'
    commands = ''.join(_lines(controls))
    forced = re.findall(r'\b(?:poke|kill|warp|force|summon)\b',commands,re.I)
    info = dict(log_present=path.is_file(), quest=quest, expected_role=role, role_ready=ready,
                role_changes=other_role, disconnects=losses, town=town, regroup=regroup,
                exit_code=exit_code, controls_present=bool(commands.strip()), forced_commands=forced,
                diagnostic_delay=injected)
    return info, tracks, frames, events, recaps, landings


def _native(path, frames):
    """Only samples with positive prior combat and the original owner can prove a kill."""
    result = dict(rows=0,valid_rows=0,invalid_rows=0,role_changes=[],split_zero_rows=0,
                  first_split=None,first_joint_zero=None,last_exclusive=None,
                  alive_pair_seen=False,positive_after_zero=False,invalid_before_zero=0,
                  live_role_change_after_zero=False)
    previous = None
    zero = [False,False]
    if not path.is_file():
        return result
    with path.open(encoding='utf-8-sig',errors='replace',newline='') as fp:
        try:
            for i,r in enumerate(csv.DictReader(fp),start=2):
                result['rows'] += 1
                try:
                    def pair(key,cast=int):
                        return [cast(r[s+'_'+key]) for s in ('host','guest')]
                    runs = pair('runs')
                    hp = pair('monsterHP')
                    ids = pair('frame')
                    rooms = pair('monsterRoom')
                    times = pair('time',float)
                    intervals = pair('interval',float)
                    if not all(math.isfinite(x) and x>=0 for x in times+intervals):
                        raise ValueError('invalid clock')
                    if not all(0<=x<=99999 for x in hp) or min(ids)<=0:
                        raise ValueError('invalid actor')
                except (KeyError,TypeError,ValueError):
                    result['invalid_rows'] += 1
                    if not result['first_joint_zero']:
                        result['invalid_before_zero'] += 1
                    continue
                after = result['first_joint_zero'] is not None
                if runs!=previous and (previous is not None or runs!=[1,0]):
                    result['role_changes'].append(dict(row=i,runs=runs,hp=hp,after_zero=after))
                previous = runs
                if runs!=[1,0] or rooms!=[1,1]:
                    if not after:
                        result['invalid_before_zero'] += 1
                    elif rooms==[1,1] and max(hp)>0:
                        result['live_role_change_after_zero'] = True
                    continue
                result['valid_rows'] += 1
                seen = [f.get(k) for f,k in zip(frames,ids)]
                skew = abs(_delta(_ms(seen[1]),_ms(seen[0]))) if all(seen) else None
                row = dict(row=i,frames=ids,hp=hp,clocks=seen,frame_skew_ms=skew,
                           poll_skew_ms=round(1000*abs(times[1]-times[0]),3),
                           max_interval_ms=round(1000*max(intervals),3))
                result['last_exclusive'] = row
                if any(v>0 and z for v,z in zip(hp,zero)):
                    result['positive_after_zero'] = True
                zero = [z or value==0 for z,value in zip(zero,hp)]
                if min(hp)>0:
                    result['alive_pair_seen'] = True
                elif hp!=[0,0]:
                    result['split_zero_rows'] += 1
                    if result['first_split'] is None:
                        result['first_split'] = row
                elif result['alive_pair_seen'] and not after:
                    result['first_joint_zero'] = row
        except csv.Error:
            result['invalid_rows'] += 1
            result['invalid_before_zero'] += 1
    return result



def _finisher(path, sent, seen, tracks):
    """Only recognize an overkill from the last confirmed strike and adjacent HP markers."""
    if not sent or not tracks:
        return None
    last = max(sent)
    kind, amount = sent[last]
    if kind!='hit' or seen.get(last)!=sent[last]:
        return None
    zero = next((n for n,(_,hp) in tracks.items() if hp==0),None)
    if not zero or zero-1 not in tracks or zero-2 not in tracks:
        return None
    prior,remaining = tracks[zero-1]
    if not 0 < remaining < amount or tracks[zero-2][1] < remaining:
        return None
    if any(hp != 0 for k,(_,hp) in tracks.items() if k>=zero):
        return None
    start = next(iter(tracks.values()))[1]
    if sum(value for k,(_,value) in sent.items() if k!=last)!=start-remaining:
        return None
    stamp = next((line[:14] for line in _lines(path) if STAMP.match(line)
                  and f'[field-hit] sent {last} amount {amount}' == line[14:].strip()),None)
    if not stamp:
        return None
    delta = _delta(_ms(tracks[zero][0]),_ms(stamp))
    if not 0<=delta<=100 or not 0<=_delta(_ms(stamp),_ms(prior))<=100:
        return None
    return dict(event=last, hit_time=stamp, remaining=remaining, full_hit=amount,
                effective=remaining, excess=amount-remaining, zero_marker=zero,
                time_to_zero_ms=delta)

def _receipts(sent,seen,recaps,tracks,markers,finisher=None):
    missing = set(sent)-set(seen)
    wrong = sorted(k for k,v in seen.items() if sent.get(k)!=v)
    recovered = []
    for through,count,total in recaps:
        ids = sorted(k for k in missing if k<=through)
        valid = (0<through<=max(sent,default=0) and count==len(ids)>0 and
                 sum(sent[k][1] for k in ids)==total)
        recovered.append(dict(through=through,ids=ids,count=count,total=total,valid=valid))
        if valid:
            missing.difference_update(ids)
    start = next(iter(tracks.values()))[1] if tracks else None
    end = next(reversed(tracks.values()))[1] if tracks else None
    marker_end = next(reversed(markers.values()))[1] if markers else None
    amount = sum(v for _,v in sent.values())
    neutral = sum(v for kind,v in sent.values() if kind=='loss')
    guest_total = sum(v for _,v in seen.values())+sum(x['total'] for x in recovered if x['valid'])
    loss = start-end if tracks else None
    excess = finisher['excess'] if finisher else 0
    marker_conflicts = [k for k,(_,hp) in markers.items() if k not in tracks or tracks[k][1]!=hp]
    continuous = bool(sent) and sorted(sent)==list(range(1,len(sent)+1))
    return dict(owner_events=len(sent), received=len(seen), owner_sequence_complete=continuous,
                missing=sorted(missing), wrong=wrong, recaps=recovered, start=start,end=end,
                marker_end=marker_end, marker_conflicts=marker_conflicts, observed_hp_loss=loss,
                attributable=amount-neutral, neutral=neutral, damage=amount, guest_total=guest_total,
                raw_loss_minus_damage=loss-amount if tracks else None,
                effective_damage=amount-excess, overkill=excess, finisher=finisher,
                unexplained=loss-(amount-excess) if tracks else None,
                reconciled=bool(continuous and not wrong and not missing and
                                all(x['valid'] for x in recovered) and loss==amount-excess and amount==guest_total))


def analyze(folder):
    """Return evidence, failures and incomplete steps without requiring a completed quest."""
    folder = Path(folder)
    checks, conflicts = {}, []
    h,g = [_log(folder,slot,conflicts) for slot in range(2)]
    sessions = dict(zip(SEATS,(h[0],g[0])))
    tracks, markers = h[1],g[1]
    obs = _native(folder/'observations.csv',(h[2],g[2]))
    finisher = _finisher(folder/'HunterA.txt',h[3],g[3],tracks)
    damage = _receipts(h[3],g[3],g[4],tracks,markers,finisher)
    zero = next((k for k,v in tracks.items() if v[1]==0),None)
    death = tracks[zero][0] if zero is not None else None
    live = [at for at,hp in tracks.values() if hp>0 and
            (death is None or _delta(_ms(at),_ms(death))<=0)]
    last_live = live[-1] if live else None
    screenshots = {}
    for slot,(seat,info) in enumerate(sessions.items()):
        checks[seat+'_quest_10106_pair'] = bool(info['quest'] and info['role_ready'])
        checks[seat+'_controls'] = bool(info['controls_present'] and not info['forced_commands']
                                       and not info['diagnostic_delay'])
        checks[seat+'_session_intact'] = bool(info['quest'] and info['regroup'] and
                                             not info['role_changes'] and not info['disconnects'])
        checks[seat+'_returned_to_hub'] = bool(death and info['town'] and info['regroup'] and
             _delta(_ms(info['town']),_ms(death))>0 and _delta(_ms(info['regroup']),_ms(info['town']))>=0)
        checks[seat+'_clean_exit'] = info['exit_code']=='0'
        for key in ('disconnects','role_changes','forced_commands','diagnostic_delay'):
            if info[key]:
                conflicts.append(seat+' '+key)
        screenshots[seat] = {}
        for shot in SHOTS:
            status = _png(folder/seat/f'{shot}{slot}.png')
            screenshots[seat][shot] = status
            checks[seat+'_'+shot] = status=='present'
    joint = obs['first_joint_zero']
    final = obs['last_exclusive']
    checks['exclusive_actor_roles'] = bool(obs['valid_rows'] and not obs['invalid_before_zero']
                                           and not obs['live_role_change_after_zero'])
    checks['native_zero_both'] = bool(joint and final and final['hp']==[0,0]
                                      and not obs['positive_after_zero'])
    checks['owner_zero'] = bool(death and live and damage['end']==0)
    checks['marker_identity'] = bool(markers and not damage['marker_conflicts'])
    checks['damage_reconciled'] = damage['reconciled']
    if obs['invalid_before_zero'] or obs['positive_after_zero']:
        conflicts.append('invalid ownership or actor history before finish')
    if obs['live_role_change_after_zero']:
        conflicts.append('ownership changed with a live monster after the joint zero reading')
    if obs['first_split'] and not joint:
        conflicts.append('only one native actor reached zero')
    if death and any(hp>0 and _delta(_ms(at),_ms(death))>0 for at,hp in tracks.values()):
        conflicts.append('owner HP returned after death')
    if damage['wrong'] or damage['marker_conflicts'] or any(not r['valid'] for r in damage['recaps']):
        conflicts.append('inconsistent marker or receipt')
    if death and not damage['reconciled']:
        conflicts.append('terminal damage accounting incomplete')
    if death and final and min(final['hp'])>0:
        conflicts.append('owner death lacks native zero evidence')
    for landing in g[5]:
        elapsed = _delta(_ms(last_live),_ms(landing['time'])) if last_live else None
        landing['alive_ms'] = elapsed if elapsed is not None and elapsed>=0 else None
    duration = g[5][-1]['alive_ms'] if g[5] else None
    checks['post_landing_alive_observed'] = bool(duration is not None and duration>0)
    incomplete = [step for step,ok in checks.items() if not ok]
    passed = not incomplete and not conflicts
    return dict(scope='One same-PC quest per folder. Actor HP comes from observations.csv under '
                'host/guest ownership 1/0. A displayed zero marker alone cannot establish guest death. '
                'The guest chart may stop before it displays the final owner packet. Neutral damage '
                'requires explicit field-loss events. Alive duration ends at the last positive owner '
                'marker before the first zero, never the corpse or results timer. PNG structure is '
                'checked separately for each seat. Inspect the images manually for the objective, '
                'stamp, results and return to the hub. Movement and flight quality require their own audit.',
                passed=passed, status='conflict' if conflicts else 'complete_evidence' if passed else 'incomplete',
                checks=checks,incomplete=incomplete,conflicts=conflicts,sessions=sessions,
                observations=obs,receipts=damage,screenshots=screenshots,
                first_zero_marker=zero,first_zero_time=death,last_positive_time=last_live,
                guest_displayed_zero=damage['marker_end']==0 if markers else None,
                terminal_marker_missing=bool(death and damage['marker_end']!=0),
                manual_review_required=True,
                landings=g[5],post_landing_alive_ms=duration)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path)
    print(json.dumps(analyze(parser.parse_args().folder),indent=2,allow_nan=False))
