"""Read-only finish evidence for one archived two-hunter Tandem hunt."""
import argparse
import csv
import json
import math
from pathlib import Path
import re

from drift_metrics import _delta, _ms
from settle_finish import SEATS, STAMP, _lines, _log, _native, _png

SHOTS = ('Objective','Stamp','Rewards','Box','Pay','Results','Regroup','EndTrial')
STAMPS = ('Stamp','StampAfter','StampBefore','StampEarly','StampLate',
          'StampSlow','StampSlower','StampLast')


def _screens(folder, slot):
    status, files, stamps = {}, {}, {}
    for shot in SHOTS:
        names = STAMPS if shot=='Stamp' else (shot,)
        candidates = {f'{name}{slot}.png':_png(folder/f'{name}{slot}.png') for name in names}
        selected = next((name for name,value in candidates.items() if value=='present'),None)
        files[shot] = selected
        status[shot] = 'present' if selected else 'invalid' if 'invalid' in candidates.values() else 'missing'
        if shot=='Stamp':
            stamps = {name:value for name,value in candidates.items() if value!='missing'}
    return status,files,stamps


def _faints(path, frames, joint):
    """Count one positive-to-zero transition per episode, including a recovery if seen."""
    report = {s:dict(samples=0,invalid_rows=0,first_hp=None,last_hp=None,minimum_hp=None,
                     max_gap_ms=None,initial_zero=False,count=0,episodes=[]) for s in SEATS}
    previous = [None,None]
    if not path.is_file():
        return report
    with path.open(encoding='utf-8-sig',errors='replace',newline='') as stream:
        try:
            for i,row in enumerate(csv.DictReader(stream),2):
                if joint and i>joint['row']:
                    break
                for slot,prefix in enumerate(('host_','guest_')):
                    record = report[SEATS[slot]]
                    prev = previous[slot]
                    try:
                        hp = int(row[prefix+'hp'])
                        frame = int(row[prefix+'frame'])
                        now = float(row[prefix+'time'])
                        if not (0<=hp<=65535 and frame>0 and math.isfinite(now) and now>=0):
                            raise ValueError('invalid hunter sample')
                        if prev and (now<prev['time'] or frame<prev['frame']):
                            raise ValueError('out-of-order hunter sample')
                    except (TypeError,ValueError,KeyError):
                        record['invalid_rows'] += 1
                        continue
                    event = dict(row=i,frame=frame,time=now,clock=frames[slot].get(frame),hp=hp)
                    if prev is None:
                        record.update(first_hp=hp,minimum_hp=hp,initial_zero=hp==0)
                    else:
                        gap = round(1000*(now-prev['time']),3)
                        record['max_gap_ms'] = max(record['max_gap_ms'] or 0.,gap)
                        if prev['hp']>0 and hp==0:
                            record['episodes'].append(dict(before=prev,zero=event,zero_samples=0,recovery=None))
                            record['count'] += 1
                    if record['episodes']:
                        episode = record['episodes'][-1]
                        if hp==0:
                            episode['zero_samples'] += 1
                        elif episode['recovery'] is None:
                            episode['recovery'] = event
                    record['samples'] += 1
                    record['last_hp'] = hp
                    record['minimum_hp'] = min(record['minimum_hp'],hp)
                    previous[slot] = event
        except csv.Error:
            for record in report.values():
                record['invalid_rows'] += 1
    return report


def _after(later, earlier, strict=False):
    return bool(later and earlier and _delta(_ms(later),_ms(earlier)) >= int(strict))


def post_clear_marker(path, native):
    """Isolate a zero-HP serial reset between the clear stamp and rewards.

    Retain the original role warning. Never accept live role changes, positive
    HP, extra packets following the reset or a reset during combat.
    """
    joint = native.get('first_joint_zero')
    if (not joint or not all(joint['clocks']) or native['positive_after_zero']
        or native['invalid_before_zero'] or native['live_role_change_after_zero']):
        return None
    stamp = reset = menu = zero = None
    for number,line in enumerate(_lines(path),1):
        if not STAMP.match(line):
            continue
        ts = line[:14]
        if '[vk] saved shots/Stamp1.png ' in line:
            stamp = ts
        if '[field-track] used ' in line and ' hp 0 ' in line:
            zero = ts
        if reset:
            if any(tag in line for tag in ('[field-track]','[field-hit]','[field-loss]','[duet-contact]')):
                return None
            if not menu and '[prompts] context: menus' in line:
                menu = ts
        elif '[field-track] sent ' in line:
            if not (stamp and zero and '[field-track] sent 1 hp 0 pos ' in line
                    and _after(stamp,zero,True) and _after(ts,stamp,True)
                    and all(_after(stamp,at,True) for at in joint['clocks'])):
                return None
            reset = dict(time=ts,line=number,stamp=stamp,guest_zero=zero,serial=1,hp=0)
    if reset and menu and 0<_delta(_ms(menu),_ms(reset['time']))<=500:
        return dict(reset,menus=menu,ms_to_menu=_delta(_ms(menu),_ms(reset['time'])))
    return None


def analyze(folder):
    """Accept missing logs, CSVs and images as incomplete evidence. Never write a report."""
    folder = Path(folder)
    checks,conflicts = {},[]
    host,guest = [_log(folder,slot,conflicts) for slot in (0,1)]
    sessions = dict(zip(SEATS,(host[0],guest[0])))
    frames = (host[2],guest[2])
    path = folder/'observations.csv'
    obs = _native(path,frames)
    joint,last = obs['first_joint_zero'],obs['last_exclusive']
    faints = _faints(path,frames,joint)
    tracks = host[1]
    zero = next((serial for serial,(_,hp) in tracks.items() if hp==0),None)
    death = tracks[zero][0] if zero is not None else None
    positive = [(at,hp) for at,hp in tracks.values() if hp>0]
    revived = zero is not None and any(hp>0 for serial,(_,hp) in tracks.items() if serial>zero)
    checks['owner_zero'] = bool(death and positive and _after(death,positive[-1][0]) and not revived)
    checks['exclusive_actor_roles'] = bool(obs['valid_rows'] and not obs['invalid_before_zero']
                                            and not obs['live_role_change_after_zero'])
    checks['native_zero_both'] = bool(joint and last and last['hp']==[0,0] and not obs['positive_after_zero'])
    if revived or obs['positive_after_zero']:
        conflicts.append('positive monster HP after zero')
    if obs['role_changes'] and (obs['invalid_before_zero'] or obs['live_role_change_after_zero']):
        conflicts.append('unexpected live actor ownership')
    screenshots,files,stamps = {},{},{}
    reset = post_clear_marker(folder/'HunterB.txt',obs)
    for slot,(name,session) in enumerate(sessions.items()):
        # Require town followed by two people in the correct hub slot after death.
        # A paired area 0 can also appear at the start of the hunt.
        exits = [line[:14] for line in _lines(folder/(name+'.txt'))
                 if STAMP.match(line) and '[exit] code ' in line]
        session['exit_time'] = exits[-1] if exits else None
        if len(exits)>1 or session['exit_code'] not in (None,'0'):
            conflicts.append(name+' repeated or abnormal exit')
        for key in ('role_changes','disconnects','forced_commands','diagnostic_delay'):
            if (key=='role_changes' and slot==1 and reset and session[key]==[
                    dict(time=reset['time'],role='sent',serial=1)]):
                continue
            if session[key]:
                conflicts.append(name+' '+key)
        checks[name+'_quest_10106_pair'] = bool(session['quest'] and session['role_ready'])
        checks[name+'_controls'] = bool(session['controls_present'] and not session['forced_commands']
                                        and not session['diagnostic_delay'])
        checks[name+'_returned_to_hub'] = bool(_after(session['town'],death,True) and
                _after(session['regroup'],session['town']) and not session['disconnects'])
        checks[name+'_clean_exit'] = bool(len(exits)==1 and session['exit_code']=='0' and
                _after(session['exit_time'],session['regroup']))
        checks[name+'_hunter_samples'] = bool(faints[name]['samples'] and not faints[name]['invalid_rows'])
        screenshots[name],files[name],stamps[name] = _screens(folder/name,slot)
        for shot,value in screenshots[name].items():
            checks[name+'_'+shot] = value=='present'
    joint_defeat = all(checks[k] for k in ('exclusive_actor_roles','native_zero_both','owner_zero'))
    paired_town = all(checks[s+'_returned_to_hub'] for s in SEATS)
    checks['both_regrouped_before_exit'] = all(_after(a['exit_time'],b['regroup'])
        for a in sessions.values() for b in sessions.values())
    orderly = checks['both_regrouped_before_exit'] and all(checks[s+'_clean_exit'] for s in SEATS)
    incomplete = [name for name,ok in checks.items() if not ok]
    passed = not incomplete and not conflicts
    return dict(scope='One same-PC quest 10106. A positive owner history and both native monster HP '
                'readings at zero establish defeat. The guest marker can miss the last update. '
                'Faints count observed hunter HP transitions from positive to zero through the '
                'joint defeat. Gaps can hide events. A recovery records the next positive sample. '
                'Inspect both sets of images for content. PNG framing and checksums alone cannot '
                'confirm the stamp or results. Damage attribution is audited separately.',
                post_clear_marker=reset,passed=passed,status='conflict' if conflicts else 'complete_evidence' if passed else 'incomplete',
                checks=checks,incomplete=incomplete,conflicts=conflicts,joint_defeat=joint_defeat,
                paired_town=paired_town,orderly_exits=orderly,sessions=sessions,observations=obs,
                first_positive_hp=positive[0][1] if positive else None,first_zero_marker=zero,
                first_zero_time=death,last_positive_time=positive[-1][0] if positive else None,
                faints=faints,screenshots=screenshots,screenshot_files=files,stamp_candidates=stamps,
                manual_review_required=True)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path)
    print(json.dumps(analyze(parser.parse_args().folder),indent=2,allow_nan=False))
