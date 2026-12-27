"""Verify the Tandem archive. A successful quest is independent of fix coverage."""
import json
from collections import Counter

from build_tandem import ARCHIVE, check
from verify_duet import flights, landings, movement, sha
import tandem_anomalies
import tandem_combat
import tandem_departure
import tandem_end
import tandem_motion


def verify():
    if not __debug__:
        raise RuntimeError('Run with assertions enabled')
    build = check()
    assert build == json.loads((ARCHIVE/'Build.json').read_text())
    folder = ARCHIVE/'Live'
    logs = {}
    for name in ('HunterA', 'HunterB'):
        trace, inputs = folder/(name+'.txt'), folder/name/'input.txt'
        raw = trace.read_text(errors='replace')
        commands = inputs.read_text(errors='replace').splitlines()
        assert 'tandem-test/engine_modules/CircularHUD/CircularHUD.dll' in raw
        assert '/pond-night/mods/' in raw and '[duet-contact]' in raw
        assert not any(tag in raw for tag in ('[echo-shadow]', '[test-delay]', '[duet-stall]'))
        assert [s for s in commands if s.startswith('fps ')][-1:] == ['fps 30']
        assert not any(s.lower().startswith(('poke ', 'teleport ', 'warp ', 'freeze ')) for s in commands)
        logs[name] = dict(trace=sha(trace), input=sha(inputs))
    del raw, commands
    combat = tandem_combat.analyze(folder)
    end = tandem_end.analyze(folder)
    motion = tandem_motion.analyze(folder)
    f = flights(folder)
    landing = landings(folder)
    routes = movement(folder, f)
    ground, retry = motion['ground'], motion['retry']
    assert ground['commits'] == len(combat['ground_echo']) == len(routes['natural'])
    assert retry['attempts'] == len(combat['flight_retry']) == len(routes['retries'])
    assert not routes['shadow']
    rejected = ground['rejected_candidates']
    ground['rejection_summary'] = dict(
        unique_serials=len(rejected), by_action=dict(Counter(str(r['action']) for r in rejected)),
        with_close_match=sum(r['matched'] for r in rejected),
        eligible_action=sum(r['action'] in (22023, 7687, 23303) for r in rejected),
        owner_pose_confirmed=sum(r['verified_owner_pose'] for r in rejected))
    overlap = combat['damage']['overlap']
    trial = dict(
        scope='One live local pair with recorded controller inputs. A missing trigger remains untested.',
        evidence_complete=end['passed'],
        paired_attacks=sum(c['both'] for c in combat['controls']),
        paired_attacks_in_patch=sum(c['both_in_patch'] for c in combat['controls']),
        corroborated_pairs=overlap['corroborated_pairs'],
        corroborated_pairs_in_patch=sum(c['both_in_patch'] is True for c in combat['overlap_patch']),
        verified_ground_corrections=ground['verified_commits'],
        verified_retry_advances=retry['verified_new_draws'])
    return dict(trial=trial, build=build, logs=logs, combat=combat, end=end, motion=motion,
                routes=routes, flights=f, landings=landing,
                supplemental=tandem_anomalies.analyze(folder),
                offline_departure_comparison=tandem_departure.analyze(folder))


if __name__ == '__main__':
    result = verify()
    print('Trial', result['trial'])
    print('Completion', result['end']['incomplete'], result['end']['conflicts'])
    print('Final balance', result['combat']['finish']['balance'])
    print('Ground', result['motion']['ground']['rejection_summary'])
    print('Retry', result['motion']['retry']['attempts'])
    (ARCHIVE/'Verification.json').write_text(json.dumps(result, indent=2, allow_nan=False)+'\n')
