"""Read a Grove pair without controlling clients or writing in either profile.

python -B verify_grove_live.py
python -B verify_grove_live.py "path/to/Live"
python -B verify_grove_live.py --pair spruce

All readers use the same bounded snapshot. A current file hash corroborates a
logged path. It cannot independently establish what was loaded in the past.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory

import duet_damage
import ground_live
import settle_finish
import tandem_motion
import verify_cairn_live as flights
from drift_metrics import _ms, _delta

LAB=flights.LAB
REVIEW=Path(__file__).resolve().parents[2]/'Review/Expedition'
SEATS=('HunterA','HunterB')
STAGE=LAB/'fern-field-sync/mods/Connected Frontier/romfs/nativeNX/arc/stage/m01n/a01.arc'
MODULE=LAB/'cairn-release/engine_modules/CircularHUD/CircularHUD.dll'
STAGE_LOG=re.compile(r'\[mods\] Connected Frontier: romfs (.+?)/mods/Connected Frontier/romfs\s*$')
HUD_LOG=re.compile(r'\[engine modules\] CircularHUD: starting (.+?)/engine_modules/CircularHUD/CircularHUD\.dll \(API \d+\)')
COUNTS=('glide','field-track','field-hit','field-loss','field-recap','damage','duet-contact',
        'flight-lift','flight-retry','crest-air','valley-hold','valley-resume','glide-ground',
        'echo-start','ground-echo','echo-live','rollback','test-delay','duet-stall')


def _hash(path):
    if not path.is_file():
        return None
    with path.open('rb') as fp:
        return hashlib.file_digest(fp,'sha256').hexdigest()


def _inputs(folder,pair):
    name=flights._pair_name(pair)
    base=Path(folder)
    if base.name=='log.txt':
        base=base.parent
    if base.name in (name+'0',name+'1'):
        base=base.parent
    if (base/'Live').is_dir():
        base=base/'Live'
    archived=base.name.lower()=='live' or any((base/(n+'.txt')).is_file() for n in SEATS)
    seats=[base/n if archived else base/(name+str(i)) for i,n in enumerate(SEATS)]
    paths={n+'.txt':base/(n+'.txt') if archived else seats[i]/'log.txt' for i,n in enumerate(SEATS)}
    for csv in ('observations.csv','actions.csv'):
        paths[csv]=(base if archived else seats[0])/csv
    screenshots={}
    for i,(n,seat) in enumerate(zip(SEATS,seats)):
        paths[n+'/input.txt']=seat/'input.txt'
        shots=seat if archived and not (seat/'shots').is_dir() else seat/'shots'
        screenshots[n]=len(list(shots.glob('*.png')))
        for phase in settle_finish.SHOTS:
            filename=f'{phase}{i}.png'
            image=shots/filename
            if archived and not image.is_file() and (base/filename).is_file():
                image=base/filename
                screenshots[n]+=1
            paths[n+'/'+filename]=image
    return paths,screenshots


def _snapshot(paths,scratch):
    # Take both limits before reading either file. Only copy complete records,
    # apart from a static final input command which may lack a newline.
    sizes={name:path.stat().st_size for name,path in paths.items() if path.is_file()}
    stats={}
    for name,size in sizes.items():
        path=paths[name]
        with path.open('rb') as fp:
            data=fp.read(size)
        partial=False
        if name in ('HunterA.txt','HunterB.txt','observations.csv','actions.csv'):
            partial=bool(data and not data.endswith(b'\n'))
            if partial:
                data=data[:data.rfind(b'\n')+1]
            stats[name]=dict(path=str(path),bytes_read=len(data),partial_final_line=partial,
                             sha256=hashlib.sha256(data).hexdigest())
        dest=scratch/name
        dest.parent.mkdir(exist_ok=True)
        dest.write_bytes(data)
    return stats


def _scan(path):
    counts=Counter()
    stage=set()
    hud=set()
    loaded=False
    applied=False
    first_zero=None
    last_zero=None
    positive_after=False
    sent=[]
    received={}
    for row,line in enumerate(settle_finish._lines(path),1):
        if not settle_finish.STAMP.match(line):
            continue
        stamp=line[:14]
        fields=line.split(None,2)
        if len(fields)<2:
            continue
        tag=fields[1].strip('[]')
        counts[tag]+=1
        if tag in ('mods','romfs','engine'):
            norm=line.replace('\\','/').strip()
            if m:=STAGE_LOG.search(norm):
                stage.add(m[1])
            if m:=HUD_LOG.search(norm):
                hud.add(m[1])
            loaded |= '[engine modules] CircularHUD: loaded (Circular HUD)' in line
            applied |= '[romfs] mod ' in norm and '/mods/Connected Frontier/romfs:' in norm and 'applying them' in norm
        elif tag=='field-track':
            m=settle_finish.TRACK.search(line)
            if not m or m[1]!='sent':
                continue
            if int(m[3])==0:
                last_zero=dict(serial=int(m[2]),time=stamp,line=row)
                first_zero=first_zero or last_zero
            elif first_zero:
                positive_after=True
        elif tag in ('field-hit','field-loss'):
            m=settle_finish.EVENT.search(line)
            if not m:
                continue
            seq=int(m[3])
            if m[2]=='sent':
                sent.append(dict(seq=seq,kind=m[1],amount=int(m[4]),time=stamp,line=row))
            else:
                received[seq]=(stamp,m[1],int(m[4]))
    identity=dict(stage_roots=sorted(stage),module_roots=sorted(hud),
                  module_loaded=loaded,mod_applied=applied)
    return dict(identity=identity,tags={k:counts[k] for k in COUNTS},zero=first_zero,
                last_zero=last_zero,positive_after_zero=positive_after,sent=sent,received=received)


def _identity(scans):
    def expected(file,keys):
        try:
            data=json.loads((REVIEW/file).read_text())
            for k in keys:
                data=data[k]
            return data
        except (OSError,ValueError,KeyError,TypeError):
            return None
    stage=expected('Fern/Installed.json',('builds','sync','stage'))
    hud=expected('Cairn/Terminal/Build.json',('release','hud'))
    # Do not resolve or open arbitrary paths supplied by a log.
    disk_stage,disk_hud=_hash(STAGE),_hash(MODULE)
    seats={}
    for name,scan in zip(SEATS,scans):
        row=scan['identity']
        def matches(roots,key):
            return {s.casefold() for s in roots}=={(LAB/key).as_posix().casefold()}
        seats[name]=dict(row,fern_sync_path=matches(row['stage_roots'],'fern-field-sync'),
                         cairn_release_path=matches(row['module_roots'],'cairn-release'))
    paths=all(all(s[k] for k in ('fern_sync_path','cairn_release_path','module_loaded','mod_applied'))
              for s in seats.values())
    return dict(seats=seats,both_expected_paths_and_loads=paths,
                expected_stage_sha256=stage,current_stage_sha256=disk_stage,
                expected_hud_sha256=hud,current_hud_sha256=disk_hud,
                current_files_match=bool(stage and hud and stage==disk_stage and hud==disk_hud),
                limit='Logged paths and current local hashes are separate evidence. '
                      'No in-process hash or rendered scenery is inferred.')


def _terminal(scans,finish,health):
    host,guest=scans
    zero=host['zero']
    last=host['last_zero']
    earlier=[]
    later=[]
    late_receipts=[]
    if zero:
        for event in host['sent']:
            if event['line']>zero['line']:
                later.append(event)
                continue
            earlier.append(event)
            receipt=guest['received'].get(event['seq'])
            if (receipt and receipt[1:]==(event['kind'],event['amount']) and
                    _delta(_ms(receipt[0]),_ms(zero['time']))>0):
                late_receipts.append(dict(seq=event['seq'],time=receipt[0]))
    hits=[e for e in later if e['kind']=='hit']
    neutral=[e for e in later if e['kind']=='loss']
    supported=bool(finish['checks']['native_zero_both'] and finish['checks']['owner_zero']
                   and finish['checks']['exclusive_actor_roles'] and not host['positive_after_zero'])
    if not zero:
        status='no_owner_zero_marker'
    elif hits:
        status='owner_hit_sent_after_zero'
    elif not supported:
        status='incomplete_or_conflicting_native_finish'
    elif not health['reconciled']:
        status='receipts_or_health_unreconciled'
    else:
        status='no_later_owner_hit_in_snapshot'
    return dict(status=status,first_owner_zero=zero,last_owner_zero=last,
                observed_zero_span_ms=_delta(_ms(last['time']),_ms(zero['time'])) if zero else None,
                owner_positive_after_zero=host['positive_after_zero'],native_finish_supported=supported,
                last_before_zero=earlier[-1] if earlier else None,post_zero_owner_hits=hits,
                post_zero_neutral=neutral,earlier_numbers_received_after_zero=late_receipts,
                guard_activation_observed=None,
                limit='Uses owner log order. An earlier number may arrive after death. '
                      'Neutral losses settle separately. Release has no trace for omitted callbacks '
                      'or pre-callback HP. A quiet ending cannot prove the guard ran.')


def _damage(d):
    overlap=d['overlap']
    both=[p for p in overlap['pairs'] if p['both_receipts']]
    same=[p for p in both if p['same_draw_interval']]
    examples=sorted(both,key=lambda p:(not p['same_draw_interval'],abs(p['host_difference_ms'])))[:8]
    fields=('melee','report','host_difference_ms','melee_amount','report_amount',
            'melee_time','report_time','same_draw_interval','receipt_times')
    return dict(health=d['health'],issues=d['issues'],seats={s:d[s] for s in ('host','guest')},
                numbered_kinds=d['host_numbers'],unverified_displays=d['unverified_displays'],
                neutral=d['neutral'],host_melee=overlap['host_melee'],host_reports=overlap['host_reports'],
                pairs_within_100ms=overlap['host_pairs_within_100ms'],pairs_with_both_receipts=len(both),
                both_receipts_same_draw_interval=len(same),
                distinct_received_melees=len({p['melee'] for p in both}),
                distinct_received_reports=len({p['report'] for p in both}),
                examples=[{k:p[k] for k in fields} for p in examples],
                limit='Pairs compare accepted owner melee and remote report displays on one target '
                      'within 100 ms. Both receipts require matching IDs, amounts, expected tones '
                      'and guest displays within 750 ms. A shared pair of adjacent owner draws '
                      'does not prove identical simulation frames or the remote attack class.')


def _movement(folder):
    report=flights.analyze(folder)
    result=flights.summary(report)
    for entry,w,landing in zip(result['flights'],report['windows'],report['landings'],strict=True):
        entry.update(complete=w['complete'],unmatched_draws=w['all_draws']['without_fresh_match'],
                     same_publication_xyz=w['all_draws']['same_publication_xyz'],
                     timed_xyz=w['all_draws']['timed_xyz'],extra_high_draws=landing.get('extra_high_draws'),
                     confirmation_ms=landing.get('confirmation_ms'))
    result['limit']=report['scope']
    return result


def _ground(folder):
    motion=tandem_motion.analyze(folder)['ground']
    holds=ground_live.analyze(folder)
    return dict(armed_serials=motion['armed_serials'],commits=motion['commits'],
                verified_first_draws=motion['verified_commits'],unconfirmed_arms=motion['unconfirmed_arms'],
                diagnostic_checks_available=motion['diagnostic_checks_available'],
                echo_events=[{k:e.get(k) for k in ('serial','hp','initial_gap','age_ms','paired_arm',
                    'verified_owner_pose','verified_first_draw','corroborated_decision')} for e in motion['events']],
                holds={k:holds[k] for k in ('coverage','held_checks','test_delay_count','incident_count',
                                             'observed_recoveries')},
                hold_outcomes=[e['outcome'] for e in holds['incidents']],
                limit='Echo actions, ground holds and flight retries have separate triggers. '
                      'Without echo-live, rejected decisions and approval timing are unavailable. '
                      'Zero events give no coverage.')


def analyze(folder=LAB,pair='grove'):
    if not __debug__:
        raise RuntimeError('Keep assertions enabled for the evidence readers')
    paths,screens=_inputs(folder,pair)
    with TemporaryDirectory(prefix='mhgu-grove-') as tmp:
        live=Path(tmp)/'Live'
        live.mkdir()
        snapshots=_snapshot(paths,live)
        scans=[_scan(live/(s+'.txt')) for s in SEATS]
        missing=[name for name in ('HunterA.txt','HunterB.txt','observations.csv','actions.csv') if name not in snapshots]
        output=dict(scope='Bounded snapshot of one local quest. Review PNG contents separately. '
                          'Partial traces can end before a receipt, landing or return to town.',
                    snapshots=snapshots,missing=missing,png_counts=screens,
                    counts={s:r['tags'] for s,r in zip(SEATS,scans)},identity=_identity(scans))
        if any(s+'.txt' in missing for s in SEATS):
            output['status']='missing_logs'
            return output
        finish=settle_finish.analyze(live)
        damage=duet_damage.audit(live)
        output['finish']={k:finish[k] for k in ('status','incomplete','conflicts','observations',
                            'screenshots','post_landing_alive_ms','guest_displayed_zero',
                            'terminal_marker_missing','manual_review_required')}
        output['damage']=_damage(damage)
        output['terminal']=_terminal(scans,finish,damage['health'])
        for key,fn in [('flight',_movement),('ground',_ground)]:
            try:
                output[key]=fn(live)
            except (AssertionError,ValueError,IndexError,KeyError,TypeError) as exc:
                output[key]=dict(status='unverified',error=type(exc).__name__,reason=str(exc))
        output['status']='snapshot' if all(s['tags']['glide'] for s in scans) else 'missing_actor_draws'
        return output


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('folder',type=Path,nargs='?',default=LAB)
    cli.add_argument('--pair',default='grove',type=flights._pair_name)
    args=cli.parse_args()
    print(json.dumps(analyze(args.folder,args.pair),indent=2,allow_nan=False))
