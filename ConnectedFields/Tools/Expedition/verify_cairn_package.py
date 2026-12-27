"""Check the current trial and the exact launch change from the previous one."""
import json
from pathlib import Path
from build_duet import BASE, HERE, ROOT, MODULE, digest
from verify_pond import ART
import verify_valley_package as flight
from cairn_camp import build
import build_cairn as hud

HERE_OUT=BASE/'Cairn'


def verify_hunt():
    previous=flight.check()
    camp=json.loads((HERE_OUT/'Camp/Camp.json').read_text())
    assert camp==json.loads(json.dumps(build(False)))
    assert camp['source']==previous['stage']
    stage=ROOT/'cairn-night'/ART
    assert digest(stage)==camp['stage']
    launcher=HERE_OUT/'HuntLauncher.ps1.txt'
    old=HERE_OUT/'PreviousLauncher.ps1.txt'
    expected=old.read_bytes().replace(b'arbor-night\\mods',b'cairn-night\\mods')
    expected=expected.replace(previous['stage'].upper().encode(),camp['stage'].upper().encode())
    assert launcher.read_bytes()==expected
    assert expected.count(b'cairn-night\\mods')==1
    assert expected.count(camp['stage'].upper().encode())==1
    roots=json.loads((HERE_OUT/'Root/Candidate.json').read_text())
    assert roots['candidate']['stage']==camp['stage'] and roots['candidate']['area5_model_and_materials_identical']
    test=flight.load('Valley/Build.json')['test']
    data=dict(scope='Local night Sync Trial, two hunters on one PC. Runtime behavior requires separate verification.',
              stage=camp['stage'],release=previous['release'],instrumented=test,launcher=digest(launcher),
              original_day=previous['original_day'],original_night=previous['original_night'])
    if (HERE_OUT/'Run.json').exists():
        run=json.loads((HERE_OUT/'Run.json').read_text())
        assert run['test']==test['hud'] and run['release']==data['release']['hud']
        assert run['stage']==data['stage']
        live=HERE_OUT/'Live'
        for path in ('observations.csv','actions.csv'):
            assert digest(live/path)==run[path]
        assert [s['who'] for s in run['seats']]==['HunterA','HunterB']
        for seat in run['seats']:
            name=seat['who']
            assert digest(live/(name+'.txt'))==seat['logs']
            assert digest(live/name/'input.txt')==seat['input']
            assert len(list((live/name).glob('*.png')))==seat['screens']
        data['trial_manifest']=digest(HERE_OUT/'Run.json')
    assert data==json.loads((HERE_OUT/'HuntBuild.json').read_text())
    return data


def release_bytes():
    """Derive the exact permitted launcher change from the archived hunt configuration."""
    tested=verify_hunt()
    path=HERE_OUT/'Terminal/Build.json'
    guard=json.loads(path.read_text())
    assert guard['prior']==digest(hud.PRIOR) and guard['source']==digest(HERE/'build_cairn.py')
    for kind in hud.TYPES:
        old=ROOT/('highvalley-'+kind)
        new=ROOT/('cairn-'+kind)
        before=tested['release' if kind=='release' else 'instrumented']
        assert guard[kind]['baseline']==before
        assert guard[kind]['combat']==digest(new/hud.COMBAT)
        assert (new/hud.COMBAT).read_text()==hud.integrate((old/hud.COMBAT).read_text())
        assert hud.unchanged(old,new)==guard[kind]['unchanged']
        assert digest(new/hud.LOCAL)==digest(new/hud.DLL)==guard[kind]['hud']!=before['hud']
        raw=(new/hud.DLL).read_bytes()
        for tag in (b'[duet-contact]',b'[echo-live]'):
            assert (tag in raw)==(kind=='test')
        for tag in (b'[echo-shadow]',b'[test-delay]',b'[duet-stall]'):
            assert tag not in raw
        for tag in (b'[flight-lift]',b'[crest-air]',b'[flight-retry]',b'[valley-resume]',b'[ground-echo]'):
            assert tag in raw
    replay=json.loads((hud.OUT/'Replay.json').read_text())
    for kind in hud.TYPES:
        result=replay['replay']['cairn-'+kind]
        assert result['module']==guard[kind]['hud'] and result['source']==guard[kind]['combat']
        assert result['excluded']==[544] and result['combined']==1340
        assert result['previous_finisher_543']==1 and result['controls']=='passed'
    lobby=json.loads((hud.OUT/'Lobby.json').read_text())
    assert lobby['module']==guard['release']['hud']
    assert [s['who'] for s in lobby['seats']]==['HunterA','HunterB']
    for slot,seat in enumerate(lobby['seats']):
        home=hud.OUT/'Lobby'/seat['who']
        assert digest(home/'log.txt')==seat['logs'] and digest(home/'input.txt')==seat['input']
        assert digest(home/f'Hub{slot}.png')==seat['image']
        log=(home/'log.txt').read_text(errors='replace')
        assert '/cairn-release/engine_modules' in log and '/cairn-night/mods' in log
        assert f'[emsync] slot {slot}, area 0, 2 player(s) here' in log
        assert '[exit] code 0' in log and 'context: hunt' not in log
    original=(HERE_OUT/'HuntLauncher.ps1.txt').read_bytes()
    updated=original.replace(b'highvalley-release\\engine_modules',b'cairn-release\\engine_modules')
    old=tested['release']['hud'].upper().encode()
    new=guard['release']['hud'].upper().encode()
    assert updated.count(b'cairn-release\\engine_modules')==1 and updated.count(old)==1
    return updated.replace(old,new),tested,guard


def verify():
    expected,tested,guard=release_bytes()
    archived=BASE/'Fern/PreviousLauncher.ps1.txt'
    launcher=archived if archived.is_file() else HERE.parent/'Start-Field.ps1'
    assert launcher.read_bytes()==expected
    data=dict(tested,scope='Same-PC night Sync Trial after the hunt. Only the HUD damage guard changed.',
              launcher=digest(launcher),hunt_build=digest(HERE_OUT/'HuntBuild.json'),
              terminal_build=digest(hud.OUT/'Build.json'),lobby=digest(hud.OUT/'Lobby.json'),
              replay=digest(hud.OUT/'Replay.json'))
    for key,kind in [('instrumented','test'),('release','release')]:
        data[key]={k:guard[kind][k] for k in ('hud','combat')}
    return data


if __name__=='__main__':
    if not __debug__: raise RuntimeError('Enable assertions')
    data=verify()
    (HERE_OUT/'Installed.json').write_text(json.dumps(data,indent=2)+'\n')
    print(data)
