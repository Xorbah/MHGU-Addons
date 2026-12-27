"""Verify the optional local night landing release against captured pilots.
Never select a trial by its result. Include early, interrupted and missed events.
"""
import json
import math
from field import HERE, ROOT
from verify_hop import read, sha, transitions, settle_release
from verify_drift import audit, validate_run
from verify_glide import trace_flight, missed_edges
from glide_flight import analyze as flights
from contact_draws import analyze as contacts
from glide_draws import analyze as draws
from ground_live import analyze as ground

BASE=HERE.parents[1]/'Review/Expedition'
DEST=BASE/'Landing'
MODULE='engine_modules/CircularHUD'
ROM='mods/Connected Frontier/romfs/nativeNX'


def check_build():
    import importlib.util
    info=read(DEST/'Seventh/Build.json')
    previous=read(BASE/'Glide/Live/Build.json')
    installed=DEST/'Installed.json'
    deployed=installed.exists() and read(installed)['Night']['hud']==info['hud']
    target=ROOT/'cape-test'
    source=DEST/'Seventh/Source'
    day=ROOT/'frontier'
    night=ROOT/'frontier-night'
    for name,h in info['sources'].items():
        assert sha(source/name)==h,name
    spec=importlib.util.spec_from_file_location('seventh_assembler',source/'pair_hits.py')
    assembler=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(assembler)
    for name,key in [('hud_src/CircularHUD.dll','hud'),(MODULE+'/CircularHUD.dll','hud'),
                     ('hud_src/combat.h','combat'),('hud_src/hud.c','chart'),
                     (MODULE+'/circular.frag','shader')]:
        assert sha(target/name)==info[key],name
    for name,fn in [('hud_src/hud.c',assembler.integrate_chart),('hud_src/combat.h',assembler.integrate),
                    (MODULE+'/circular.frag',assembler.integrate_shader)]:
        assert (target/name).read_text()==fn((day/name).read_text()),name
    for name,key in [('loc/arc/stage/map_com/m01.arc','collision'),
                     ('arc/stage/m01n/a01.arc','stage'),('loc/arc/quest/q0010106.arc','quest')]:
        assert sha(night/ROM/name)==info[key]==previous[key]
    assert previous['hud']!=info['hud'] and previous['combat']!=info['combat']
    for key in ('chart','shader'):assert info[key]==previous[key]
    assert 'test_guest_delay' not in (target/'hud_src/combat.h').read_text()
    assert b'[test-delay]' not in (target/MODULE/'CircularHUD.dll').read_bytes()
    if deployed:
        prior=read(BASE/'Glide/Installed.json')
        release=read(installed)
        assert prior['Day']==release['Day']
        assert release['Night']==dict(prior['Night'],hud=info['hud'],combat=info['combat'])
        release=settle_release(release)
        assert sha(night/'hud_src/hud.c')==release['Night']['chart']
        for label,path in [('Day',day),('Night',night)]:
            for key,name in [('stream','frontier.bin'),('shader','circular.frag'),('hud','CircularHUD.dll')]:
                assert sha(path/MODULE/name)==release[label][key]
    return info


def check_original(current, folder, stage, changed):
    import importlib.util
    source=DEST/folder/'Source'
    prior=read(DEST/folder/'Build.json')
    for name,h in prior['sources'].items():
        if name not in changed:assert current['sources'][name]==h,name
    for key in ('quest','stage','collision','shader','chart'):
        assert prior[key]==current[key]
    for name,digest in prior['sources'].items():
        assert sha(source/name)==digest,name
    spec=importlib.util.spec_from_file_location('landing_assembler',source/'pair_hits.py')
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.integrate((ROOT/'frontier/hud_src/combat.h').read_text())==(ROOT/stage/'hud_src/combat.h').read_text()
    assert sha(ROOT/stage/'hud_src/combat.h')==prior['combat']
    assert sha(ROOT/stage/MODULE/'CircularHUD.dll')==prior['hud']
    assert prior['hud']!=current['hud']
    return prior


def check_probe(folder,build):
    """Only the dedicated guest can contain this controlled input disturbance."""
    source=folder/'test_guest_delay.h'
    stage=ROOT/'bank-probe'
    assert sha(source)==build['probe']
    assert sha(stage/MODULE/'CircularHUD.dll')==build['guest_hud']!=build['hud']
    assert sha(stage/'hud_src/combat.h')==build['guest_test_source']
    text=(stage/'hud_src/combat.h').read_text()
    call='    test_guest_delay(en,info,epoch,p,action,corroborated,now);\n'
    assert text.count(call)==1 and text.count(source.read_text())==1
    assert text.replace(source.read_text()+'\n','').replace(call,'')==(ROOT/'delta-test/hud_src/combat.h').read_text()
    assert b'[test-delay]' in (stage/MODULE/'CircularHUD.dll').read_bytes()
    baseline=(BASE/'Glide/Live/HunterA.txt').read_text(errors='replace').splitlines()
    source_pose={int(l.split()[5]):list(map(float,l.split()[10:13])) for l in baseline if '[glide] ' in l}
    rows=[l.split() for l in (folder/'HunterB.txt').read_text(errors='replace').splitlines() if '[test-delay]' in l]
    assert len(rows)<=10
    for i,w in enumerate(rows):
        assert w[3]=='old' and int(w[4])==8240+i
        assert list(map(float,w[12:15]))==source_pose[8240+i]
    return len(rows)

def ledge_events(folder):
    """Count actual callbacks independently of the reconstructed regression."""
    holds=[]
    resumes=[]
    for line in (folder/'HunterB.txt').read_text(errors='replace').splitlines():
        if '[ledge]' not in line:continue
        w=line.split()
        if w[2]=='hold':
            assert w[4::2]==['changes','stable','y']
            holds.append(dict(time=w[0],serial=int(w[3]),changes=int(w[5]),
                              stable=int(w[7]),y=float(w[9])))
        else:
            assert w[2]=='recovered' and w[4]=='armed'
            serial=int(w[3])
            assert holds and holds[-1]['changes']>=3 and holds[-1]['stable']>=2
            assert serial>holds[-1]['serial'] and int(w[5])==1
            resumes.append(dict(time=w[0],serial=serial,armed=True))
    return dict(held=len(holds),distinct=len(set(h['serial'] for h in holds)),
                holds=holds,recoveries=resumes)


def check_hunt(folder,build,*,probe=False,record_damage_gap=False):
    ident=read(folder/'Build.json')
    assert all(ident[k]==v for k,v in build.items())
    profile='cove-test'
    if folder.parent.name=='Recovery':
        profile='echo-test'
    elif folder.parent.name=='Settle':
        profile='shoal-test'
    elif folder.name in ('Live','Second'):
        profile='delta-test'
    elif folder.name=='Seventh':
        profile='cape-test'
    for seat in ['HunterA','HunterB']:
        text=(folder/(seat+'.txt')).read_text(errors='replace')
        module='bank-probe' if probe and seat=='HunterB' else profile
        assert module+'/engine_modules/CircularHUD/CircularHUD.dll' in text
        assert 'frontier-night/mods/Connected Frontier/romfs' in text
        assert '[circle] HUD pipeline 0' in text and 'frame rate target 30' in text
        assert 'frame rate target 60' not in text.split('frame rate target 30')[-1]
        if not probe or seat!='HunterB':assert '[test-delay]' not in text
    injected=check_probe(folder,ident) if probe else 0
    h=audit(folder,area_one=True)
    h['profile']=folder.name
    h['injected_inputs']=injected
    h['ground']=ground(folder)
    h['ledge']=ledge_events(folder)
    assert h['ground']['test_delay_count']==injected
    h['flight']=flights(folder)
    h['draws']=draws(folder,h['flight'],h['damage']['start'])
    h['contact']=contacts(folder,h['flight']['windows'])
    h['transitions']=transitions(folder)
    h['missed_edges']=missed_edges(folder,h['transitions'])
    h['path_confirmation']=trace_flight(folder)
    h['whole_hunt_drift_passed']=not h['movement']['marker']['sustained_over_1400']
    assert not h['flight']['unmatched_migrations']
    assert not h['contact']['unassigned_checks'] and not h['contact']['unassigned_contacts']
    # A failed damage ledger must not prevent the other measurements from being archived.
    assert h['damage']['damage']==h['damage']['guest_total']
    assert not h['damage']['missing']
    if record_damage_gap:
        assert folder.parent.name in ('Settle','Recovery')
        h['damage']['unreported']=h['damage']['loss']-h['damage']['damage']
        h['damage']['marker_matches_end']=h['damage']['end']==h['damage']['marker_end']
    else:
        assert h['damage']['damage']==h['damage']['loss']
        assert h['damage']['end']==h['damage']['marker_end']
    for w,c,m in zip(h['flight']['windows'],h['contact']['flights'],h['draws']['alignment'],strict=True):
        route=w['route']
        events=w['migration']
        assert route['name']==c['route']==m['route'] and w['hp']['alive']
        assert not w['hp']['migration_mismatches']
        if events['air']:
            assert route['name'] in ('5->2','2->1')
            assert route['within_corridor'] and route['forward_progress'] and events['ordered']
            assert all(v['position_match'] and v['action_match'] and v['hp_match']
                       for v in events['publication_matches'])
        if c['touch_ground']:
            assert c['contact_status']=='verified' and c['confirmation_preserved']
            assert c['first_draw_after_contact']['same_epoch']
            assert c['first_draw_after_contact']['airborne'] is False
            assert c['landing_count']==1
            assert w['landing']['confirmation']
    return h


def live_coverage(trials):
    boundary=[]
    landings=[]
    recoveries=[]
    for name,h in trials.items():
        for e in h['ground']['incidents']:
            if e['outcome']=='observed_recovery':
                recoveries.append(dict(profile=name,source=e['source'],held=e['hold']['checks'],
                    initial_gap=e['hold']['peak_gap'],reacquired_ms=e['reacquired']['elapsed_ms'],
                    paired_gaps=[round(v['gap'],2) for v in e['three_within_100']]))
        for f,c in zip(h['flight']['windows'],h['contact']['flights'],strict=True):
            supported=f['route']['name'] in ('5->2','2->1')
            confirmed=bool(supported and f['migration']['air']>=3 and
                f['landing']['confirmation'] and c['confirmation_status']=='verified' and
                c['landing_count']==1 and c['arrival_delay_ms'] is not None)
            row=dict(profile=name,route=c['route'],variant=c['variant'],confirmed=confirmed,
                     contact=c['contact_status'],delay_ms=c['arrival_delay_ms'],
                     extra_airborne_draws=c['extra_airborne_draws'],air=f['migration']['air'])
            landings.append(row)
            if c['route']=='2->1' and c['variant'] in ('boundary','parallel','north'):
                boundary.append(row)
    return dict(landings=landings,boundary=boundary,recoveries=recoveries)


def release_checks(runs):
    """A release requires clean clients on the new build and a full follow-up."""
    live=runs['Fifth']
    validate_run(live)
    assert live['injected_inputs']==0
    assert live['migration']['post_landing_ms']>=105000
    assert live['flight']['windows'][0]['route']['name']=='5->2'
    assert live['flight']['windows'][0]['landing']['confirmation']
    assert live['contact']['flights'][0]['extra_airborne_draws']==0
    assert all(c['confirmation_status']=='verified' and c['landing_count']==1
               for c in live['contact']['flights'] if c['route'] in ('5->2','2->1'))


def check_north_live(h):
    """Require independent native draws, not only the movement log."""
    assert not h['injected_inputs'] and not h['migration']['rewind']
    assert h['migration']['post_landing_ms']>=115000
    assert h['contact']['contacts']==1
    pair=[(w,c) for w,c in zip(h['flight']['windows'],h['contact']['flights'],strict=True)
          if c['route']=='2->1' and c['variant']=='north']
    assert len(pair)==1
    w,c=pair[0]
    assert w['route']['within_corridor'] and w['route']['forward_progress']
    assert w['migration']['air']>=3 and c['confirmation_preserved']
    assert c['drop_serial']==7714 and c['landing']['serial']==7716
    assert c['extra_airborne_draws']==0 and c['landing_confirmation_ms']>=65
    draw=c['first_draw_after_contact']
    assert draw['same_publication'] and not draw['airborne'] and draw['error_to_write']<.01
    assert draw['hp']==c['host_ground']['hp']==c['landing']['guest_hp']==c['landing']['host_hp']
    assert h['damage']['loss']==h['damage']['guest_total'] and not h['damage']['missing']


def verify():
    from verify_touchdown import replay as touchdown
    from verify_parallel import replay as parallel
    from verify_arrivals import replay as arrivals
    from verify_ground_hold import replay as hold
    from verify_boundary_contact import replay as drop
    from verify_north_contact import replay as north
    from verify_ledge import replay as ledge
    b=check_build()
    earlier_build=check_original(b,'Third','cove-test',('arrivals.h','touchdown.h'))
    original=check_original(earlier_build,'Live','delta-test',('pair_hits.py','local_pair.h'))
    tests=dict(north=north(),ledge=ledge(),boundary_contact=drop(),touchdown=touchdown(),parallel=parallel(),arrivals=arrivals(),hold=hold())
    reference=BASE/'Glide/Live'
    earlier=contacts(reference,flights(reference)['windows'])
    assert earlier['flights'][0]['extra_airborne_draws']==1
    trials={}
    for name in ('Live','Second','Third','Fourth','Fifth','Sixth','Seventh'):
        folder=DEST/name
        if not (folder/'HunterA.txt').exists():continue
        build=original if name in ('Live','Second') else b if name=='Seventh' else earlier_build
        trials[name]=check_hunt(folder,build,probe='guest_hud' in read(folder/'Build.json'))
        (folder/'Verification.json').write_text(json.dumps(trials[name],indent=2,allow_nan=False)+'\n')
    live=trials['Live']
    validate_run(live)
    assert live['migration']['post_landing_ms']>=105000
    initial=live['flight']['windows'][0]
    assert initial['route']['name']=='5->2' and initial['landing']['confirmation']
    assert live['contact']['flights'][0]['extra_airborne_draws']==0
    assert all(c['confirmation_status']=='verified' for c in live['contact']['flights'])
    assert tests['touchdown']['contacts']==1 and tests['touchdown']['landing_confirmation_ms']>=65
    coverage=live_coverage(trials)
    assert tests['north']['arrivals']==b['sources']['arrivals.h']
    assert tests['north']['policy']==b['sources']['touchdown.h']
    assert tests['north']['contacts']==1 and tests['north']['landing_confirmation_ms']>=65
    assert tests['north']['first_contact']==8930 and tests['north']['landing']==8932
    assert any(w['profile']=='Sixth' and w['variant']=='north' and not w['confirmed'] and
               w['extra_airborne_draws']==2 for w in coverage['boundary'])

    if (DEST/'Installed.json').exists():
        selected=read(DEST/'Installed.json')
        applied=b if selected['Night']['hud']==b['hud'] else earlier_build
        assert selected['Night']['hud']==applied['hud'] and selected['Night']['combat']==applied['combat']
        settle_release(selected)
        assert selected['Day']==read(DEST/'Third/Installed.json')['Day']
        assert selected['Night']==dict(read(DEST/'Third/Installed.json')['Night'],hud=applied['hud'],combat=applied['combat'])
        release_checks(trials)
        if applied is b or 'Seventh' in trials:check_north_live(trials['Seventh'])
        assert 'Third' in trials
        assert trials['Third']['injected_inputs']==0
    if 'Second' in trials:
        s=trials['Second']
        assert s['injected_inputs']==10
        assert any(r['source']=='injected' and r['profile']=='Second' for r in coverage['recoveries'])
    return dict(build=b,ledge_build=earlier_build,first_build=original,baseline=earlier,tests=tests,trials=trials,coverage=coverage)


if __name__=='__main__':
    report=verify()
    (DEST/'Verification.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    for name,h in report['trials'].items():
        print(name,h['migration'],h['damage'])
        print(h['movement']['marker'])
        for f in h['contact']['flights']:
            print(f['route'],f['variant'],f['contact_status'],f['arrival_delay_ms'],
                  f['extra_airborne_draws'],f['landing_count'])
        print('ground',h['ground']['coverage'],h['ground']['held_checks'])
