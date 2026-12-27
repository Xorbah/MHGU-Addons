"""Portable source inventory, camera work list and two-client evidence checks."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from connections import Networks
from conversion_camera import cases, review, STATIONS

ROOT = Path(__file__).resolve().parents[2]/'Review/Expedition'
SURVEY = ROOT/'Refinement/Map survey.json'
REFERENCE = ROOT/'Tandem/Verification.json'


def load(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def source(stage):
    name = stage['stage']
    if 'rooms' not in stage:
        return dict(stage=name,status='parser review',issues=stage['issues'])
    rooms = stage['rooms']
    exits = {r:[] for r in rooms}
    gates = {(g['origin'],g['index']):g for g in stage['gates']}
    if not rooms or len(exits)!=len(rooms) or len(gates)!=len(stage['gates']):
        raise ValueError(f'{name} missing rooms or duplicated physical records')
    issues = {}
    for (room,index),g in gates.items():
        exits[room].append(g['target'])
        if len(g['arrivals'])!=1 and not {'missing_arrival','ambiguous_arrival'}.intersection(g['issues']):
            raise ValueError(f'{name} missing arrival review {room}/{index}')
        if g['reverse'] is not None:
            other = gates.get(tuple(g['reverse']))
            if (not other or other['origin']!=g['target'] or other['target']!=room
                or other['reverse']!=[room,index] or g['issues'] or len(g['arrivals'])!=1):
                raise ValueError(f'{name} invalid reciprocal gate {room}/{index}')
        elif not g['issues']:
            raise ValueError(f'{name} unexplained gate {room}/{index}')
        for issue in g['issues']:
            issues.setdefault(issue,[]).append([room,index])
    if any((r,i) not in gates for r,targets in exits.items() for i in range(len(targets))):
        raise ValueError(f'{name} missing physical index')
    net = Networks.read(exits)
    for key,actual in [('exits',net.directions),('parallel',net.parallel),('one_way',net.one_way),
                       ('unresolved',net.missing),('trails',net.trails)]:
        if sorted(map(tuple,stage[key]))!=sorted(actual):
            raise ValueError(f'{name} inconsistent {key}')
    stats = stage['gate_check']
    if (len(gates)!=stats['gates'] or stats['issues']!={k:len(v) for k,v in issues.items()}
        or sum(g['reverse'] is not None for g in gates.values())!=2*stats['reciprocal_pairs']
        or sum(len(g['arrivals'])==1 for g in gates.values())!=stats['unique_arrivals']):
        raise ValueError(f'{name} inconsistent physical gate summary')
    missing = {light:sorted(set(rooms)-set(have)) for light,have in stage['assets'].items()
               if set(rooms)!=set(have)}
    return dict(stage=name,status='source survey',rooms=len(rooms),gates=len(gates),
                lighting=sorted(stage['assets']),missing_rooms=missing,
                missing_collision=stage['collision_missing'],parallel_directions=len(net.parallel),
                unresolved_targets=net.missing,gate_review=issues,
                unreachable_from_camp=net.unreachable(0) if 0 in rooms else None,
                no_walk_back_to_camp=net.unreachable(0,True) if 0 in rooms else None,
                planned_views=sum(1 for _ in cases(stage)))


def _matching_draw(draw,serial):
    return bool(draw and draw.get('same_publication') and draw['serial']==serial and
                draw.get('hp',0)>0 and 0<=draw['gap_to_target']<.03)


def _actual_pair(p):
    host,guest = p.get('host_contact'),p.get('guest_contact')
    return bool(p['corroborated'] and p['both_receipts'] and host and guest and
                not host['shot'] and guest['shot']==1 and p['melee']!=p['report'] and
                host['amount']==p['melee_amount']>0 and guest['amount']==p['report_amount']>0 and
                abs(p['host_difference_ms'])<=100 and abs(p['contact_difference_ms'])<=100 and
                0<=p['guest_to_report_ms']<=100)


def _credited(balance,health):
    return bool(balance.get('reconciled') and _totals_ok(balance,health))


def _totals_ok(balance,health):
    if not (health['owner_sequence_complete'] and
            health['owner_events']>0 and not health['missing'] and not health['wrong'] and
            all(r['valid'] for r in health['recaps']) and not health['marker_conflicts'] and
            health['damage']==health['guest_total']==balance['raw'] and
            balance['effective']==health['start']-health['end']==balance['raw']-balance['overkill']):
        return False
    if not balance['overkill']:
        return True
    proof = balance.get('same_frame_proof') or health.get('finisher')
    return bool(proof and proof['event']==health['owner_events'] and
                proof['excess']==balance['overkill']==proof['full_hit']-proof['remaining']>0 and
                proof['remaining']==proof['effective']>0 and 0<=proof['time_to_zero_ms']<=100)


def _post_clear_totals(damage, end, health, balance):
    """Distinguish a menu reset from combat. Retain the full-log warning."""
    reset = end.get('post_clear_marker')
    if not reset or reset != damage.get('post_clear_marker'):
        return False
    # post_clear_marker also verifies the stamp, two independent zeros, and
    # absence of any subsequent track, hit, loss or contact on this client.
    return bool(reset['hp']==0 and reset['serial']==1 and 0<reset['ms_to_menu']<=500
                and damage['issues']==[f"follower invalid or repeated [field-track] at line {reset['line']}"]
                and end['passed'] and end['joint_defeat'] and not end['conflicts']
                and not damage['unverified_displays'] and not health['recaps']
                and health['owner_events']==health['received'] and health['marker_end']==0
                and balance['overkill']==health['overkill']==0
                and health['observed_hp_loss']==health['damage']==health['start']
                and health['end']==health['unexplained']==0
                and _totals_ok(balance,health))


def trial(result):
    """Consume the Tandem report shape, preserving unobserved and failed cases."""
    c,m,end = result['combat'],result['motion'],result['end']
    d,finish = c['damage'],c['finish']
    if result['routes']['shadow'] or any(r['source']!='native' for r in d['stalls']['events']):
        raise ValueError('Injected or shadow runs require a separate diagnostic report')
    if not all(d[name]['ready'] and d[name]['two_hunters'] for name in ('host','guest')):
        raise ValueError('Missing two-client quest or role evidence')
    retries = m['retry']['events']
    echoes = m['ground']['events']
    calls = {e['serial']:e for e in c['flight_retry']}
    commits = {e['serial']:e for e in c['ground_echo']}
    if (len(calls)!=len(c['flight_retry']) or len(commits)!=len(c['ground_echo']) or
        len(calls)!=len(retries) or len(commits)!=len(echoes) or
        set(calls)!={e['serial'] for e in retries} or set(commits)!={e['serial'] for e in echoes}):
        raise ValueError('Motion events do not match the raw guest callback list')
    advanced = [r['serial'] for r in retries if
        r['prior_air_verified'] and r['newer_publication'] and r['new_air_before_draw'] and
        r['verified_new_draw'] and not r['interrupted'] and r['next_serial']>r['serial'] and
        r['next_serial'] in calls[r['serial']]['newer_air_before_draw'] and
        _matching_draw(r['after'],r['next_serial'])]
    recovered = [r['serial'] for r in echoes if
        r['verified_owner_pose'] and r['paired_arm'] and r['corroborated_decision'] and
        r['verified_first_draw'] and commits[r['serial']]['prior_start'] and
        r['hp']==commits[r['serial']]['hp'] and _matching_draw(r['first_draw'],r['serial']) and
        r['first_draw']['hp']==r['hp']]
    pairs = [p for p in d['overlap']['pairs'] if _actual_pair(p)]
    patch = {(p['melee'],p['report']) for p in c['overlap_patch'] if p['both_in_patch']}
    in_patch = {(p['melee'],p['report']) for p in pairs} & patch
    during = []
    for serial in recovered:
        hits = {n['seq'] for n in commits[serial].get('owner_numbers',[])
                if n['type']=='hit' and abs(n['offset_ms'])<=100}
        if any(a in hits and b in hits for a,b in in_patch):
            during.append(serial)
    health,balance = d['health'],finish['balance']
    menu_receipts = _post_clear_totals(d,end,health,balance)
    credited = _credited(balance,health) or menu_receipts
    checks = end['checks']
    captures = all(checks.get(f'{seat}_{step}') for seat in ('HunterA','HunterB')
                   for step in ('Objective','Stamp','Rewards','Results','Regroup'))
    native = finish['native']
    zero = bool(finish['owner_terminal_zero'] and finish['native_joint_zero'] and
                native['first_joint_zero'] and native['last_exclusive']['hp']==[0,0] and
                not native['positive_after_zero'] and not native['invalid_before_zero'] and
                not native['live_role_change_after_zero'] and health['start']>health['end']==0)
    complete = bool(zero and credited and captures and end['passed'] and end['joint_defeat'] and
                    end['paired_town'] and end['orderly_exits'] and not end['conflicts'] and
                    not end['incomplete'])
    landings = result['landings']['flights']
    rises = ([r['draw']['y'] if r.get('draw') and r['draw'].get('same_publication') else None
              for r in result['flights']['departures']] if 'departures' in result.get('flights',{})
             else [r['draw_error'] for r in result['routes']['lifts']])
    return dict(post_clear_receipts_verified=menu_receipts,retry_attempts=len(retries),retry_advances=advanced,
                ground_checks=m['ground']['live_checks'],ground_commits=len(echoes),
                verified_ground=recovered,ground_with_both_hits=during,
                paired_requests=sum(row['both'] for row in c['controls']),
                paired_requests_in_patch=sum(row['both_in_patch'] for row in c['controls']),
                actual_pairs=len(pairs),distinct_melee=len({p['melee'] for p in pairs}),
                distinct_shots=len({p['report'] for p in pairs}),actual_pairs_in_patch=len(in_patch),
                first_rise_y_errors=rises,
                verified_landings=sum(f['confirmation_status']=='verified' for f in landings),
                landing_windows_missing_time_pairs=sum(not f['paired_samples'] for f in landings),
                draws_same_publication=m['flight']['same_publication_xyz'],
                draws_within_10ms=m['flight']['timed_xyz'],
                numbered=health['owner_events'],strict_ledger=health['reconciled'],
                raw_damage=balance['raw'],overkill=balance['overkill'],effective_damage=balance['effective'],
                reconciled=credited,strict_warnings=d['issues'],unverified_displays=d['unverified_displays'],
                independent_zero=zero,quest_evidence_complete=complete,
                image_content_needs_review=True)


def inventory(rows):
    stages = [source(s) for s in rows]
    if len({s['stage'] for s in stages})!=len(stages):
        raise ValueError('Duplicate stage')
    valid = [s for s in stages if s['status']=='source survey']
    totals = dict(stages=len(stages),parsed=len(valid),rooms=sum(s['rooms'] for s in valid),
                  physical_exits=sum(s['gates'] for s in valid),
                  lighting_variants=sum(len(s['lighting']) for s in valid),
                  gate_light_combinations=sum(len(s['lighting'])*s['gates'] for s in valid),
                  planned_views=sum(s['planned_views'] for s in valid),
                  stages_with_parallel_gates=sum(bool(s['parallel_directions']) for s in valid),
                  stages_with_camp_review=sum(s['unreachable_from_camp']!=[] or
                                              s['no_walk_back_to_camp']!=[] for s in valid),
                  gate_flags=dict(Counter(flag for s in valid for flag,group in s['gate_review'].items()
                                          for _ in group)))
    return dict(scope='Source inventory and planned views only. No live results transfer between stages.',
                totals=totals,stations=STATIONS,stages=stages)


def worklist(rows):
    """One entry per stage, even when a gate has no surveyed arrival."""
    data = inventory(rows)
    for s,row in zip(data['stages'], rows):
        s['camera_cases'] = list(cases(row)) if 'rooms' in row else []
        s['flight_routes'] = []
        s['live_evidence'] = None
    data['camera_fields'] = ['stage','light','origin','index','target','variant','station']
    data['review'] = [
        'Resolve each physical arrival, direction and camp return against this map.',
        'Inspect both faces of the packed side panels and the native floor in motion, including low and offset views.',
        'Record takeoff, continuous and abrupt descent variants, consecutive landing draws and native fallback.',
        'Check missing and repeated publications, owner changes, timing gaps and wrong-route rejection with local traces.',
        'Compare paired hits and receipts, natural corrections, first displayed positions, results and return to hub.'
    ]
    return data


def reference(path):
    data = load(path)
    if path.resolve()==REFERENCE.resolve():
        stage = 'm01'
    else:
        stage = data['trial']['stage']
        if data['trial'].get('mode')!='natural_local_pair':
            raise ValueError('Future trial must identify a natural two-client test')
    report = dict(stage=stage,verification_sha256=sha256(path.read_bytes()).hexdigest(),evidence=trial(data))
    if path.resolve()==REFERENCE.resolve():
        image = path.parent/'Live/HunterA/Return1798311891Overlap.png'
        if image.is_file():
            report['documented_camera_issue'] = dict(location='Camp slope',source='Tandem/README.md',
                image=image.relative_to(ROOT).as_posix(),sha256=sha256(image.read_bytes()).hexdigest())
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--survey',type=Path,default=SURVEY)
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--all-plans',action='store_true')
    group.add_argument('--plan',metavar='STAGE')
    group.add_argument('--views',type=Path)
    group.add_argument('--trial',type=Path)
    parser.add_argument('--output',type=Path)
    args = parser.parse_args()
    rows = load(args.survey)
    data = inventory(rows)
    index = {s['stage']:s for s in rows}
    if args.all_plans:
        data = worklist(rows)
        data['survey_sha256'] = sha256(args.survey.read_bytes()).hexdigest()
    elif args.plan:
        data = list(cases(index[args.plan]))
    elif args.views:
        manifest = load(args.views)
        data = review(index[manifest['stage']],manifest,args.views.parent)
    else:
        data['survey_sha256'] = sha256(args.survey.read_bytes()).hexdigest()
        path = args.trial or (REFERENCE if args.survey==SURVEY and REFERENCE.is_file() else None)
        if path:
            data['local_trial'] = reference(path)
            if data['local_trial']['stage'] not in index:
                raise ValueError('Trial does not identify a surveyed stage')
    text = json.dumps(data,indent=2,allow_nan=False)+'\n'
    if args.output:
        args.output.parent.mkdir(parents=True,exist_ok=True)
        args.output.write_text(text,encoding='utf-8')
    else:
        print(text,end='')


if __name__=='__main__':
    main()
