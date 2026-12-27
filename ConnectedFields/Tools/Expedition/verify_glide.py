"""Check the live same-PC flight capture and its exact test/install builds."""
import json
import subprocess
import tempfile
from pathlib import Path

from field import ROOT,HERE
from verify_hop import read,sha,replay,transitions,measured,settle_release
from verify_drift import audit,validate_run
from glide_flight import analyze as flights
from glide_draws import analyze as draws
from pair_hits import integrate,integrate_chart,integrate_shader

BASE=HERE.parents[1]/'Review/Expedition'
DEST=BASE/'Glide'
LIVE=DEST/'Live'
MODULE=Path('engine_modules/CircularHUD')


def tests():
    zig=ROOT.parent/'windows-tools/ziglang/zig.exe'
    with tempfile.TemporaryDirectory(dir=ROOT) as temp:
        exe=Path(temp)/'glide.exe'
        subprocess.run([str(zig),'cc','-std=c11','-O0','-UNDEBUG','-Wall','-Wextra','-Werror',
                        str(HERE/'test_glide.c'),'-o',str(exe)],check=True,cwd=ROOT)
        subprocess.run([str(exe)],check=True)
    result=replay()
    return dict(cases=result['cases'],test=sha(HERE/'test_glide.c'),policy=sha(HERE/'glide.h'))


def check_build():
    info=read(LIVE/'Build.json')
    previous=read(BASE/'Airborne/Local/Build.json')
    install=DEST/'Installed.json'
    successor=BASE/'Landing/Installed.json'
    archived=LIVE/'Source'
    home=ROOT/('frontier-night' if install.exists() and not successor.exists() else 'gale-test')
    day=ROOT/'frontier'
    for file,key in [('hud_src/hud.c','chart'),('hud_src/combat.h','combat'),
                     ('hud_src/CircularHUD.dll','hud'),(MODULE/'CircularHUD.dll','hud'),
                     (MODULE/'circular.frag','shader')]:
        assert sha(home/file)==info[key],file
    combat=integrate
    if archived.exists():
        import importlib.util
        assert sha(archived/'pair_hits.py')==info['sources']['pair_hits.py']
        spec=importlib.util.spec_from_file_location('glide_assembler',archived/'pair_hits.py')
        assembler=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(assembler)
        combat=assembler.integrate
    for name,fn in [('hud_src/hud.c',integrate_chart),('hud_src/combat.h',combat),
                    (MODULE/'circular.frag',integrate_shader)]:
        assert (home/name).read_text()==fn((day/name).read_text()),name
    # Preserve the previously tested, compiled combat source and its exact
    # inputs even when the current paired HUD has acquired new guards.
    for name,digest in info['sources'].items():
        assert sha((archived if archived.exists() else HERE)/name)==digest,name
    for name in ('collision','stage','quest'):assert previous[name]==info[name]
    for name in ('hud','combat','shader'):assert previous[name]!=info[name]
    if install.exists():
        from verify_night import release
        installed=read(install)
        active=release()
        for k in ('stage','combat','hud','shader','collision','chart'):assert installed['Night'][k]==info[k]
        if successor.exists():
            updated=read(successor)
            assert installed['Day']==updated['Day']
            for key in ('stage','collision','stream','quests','shader','chart'):
                assert installed['Night'][key]==updated['Night'][key]
            landing=BASE/'Landing'
            named=read(landing/'Seventh/Build.json')
            old=read(landing/'Third/Build.json')
            build=named if named['hud']==updated['Night']['hud'] else old
            for key in ('combat','hud'):
                assert updated['Night'][key]==build[key]
            installed=settle_release(updated)
        assert installed['Day']==read(BASE/'Airborne/Installed.json')['Day']
        for name,key in [('Day','m01d'),('Night','m01n')]:
            for k,v in [('stage','archive'),('combat','combat_source'),('hud','hud'),('collision','collision')]:
                assert installed[name][k]==active[key][v]
            folder=ROOT/('frontier' if name=='Day' else 'frontier-night')
            assert installed[name]['stream']==sha(folder/MODULE/'frontier.bin')
            assert installed[name]['shader']==sha(folder/MODULE/'circular.frag')
        assert active['m01n']['quests'][10106]==info['quest']
    return info


def missed_edges(folder,decisions):
    lookup={d['serial']:d for d in decisions['checks']}
    rows=[]
    for line in (folder/'HunterB.txt').read_text(errors='replace').splitlines():
        if '[glide-edge]' not in line:continue
        w=line.split()
        assert w[3::2]==['prev','dt','origin','dt','path','ready','bridge']
        tick,prev,origin=map(int,(w[2],w[4],w[8]))
        d=lookup[tick]
        if origin==prev:continue
        assert origin+1==tick and 2<=tick-prev<=3
        assert .0<float(w[10])<float(w[6])<=.1251
        if d['kind']:
            assert int(w[14]) and not int(w[16]) and float(w[12])<=235.01
        rows.append(dict(serial=tick,time=w[0],last_seen=prev,immediate_predecessor=origin,
                         elapsed_ms=round(float(w[6])*1000,2),preceding_ms=round(float(w[10])*1000,2),
                         initial_y=d['native'],ordinary_y=d['ordinary'],final_y=d['final'],
                         host_y=d['owner'],corrected=bool(d['kind'])))
    return rows


def check_hunt(folder,profile):
    build=read(folder/'Build.json')
    for seat in ('HunterA','HunterB'):
        log=(folder/(seat+'.txt')).read_text(errors='replace')
        assert profile+'-test/engine_modules/CircularHUD/CircularHUD.dll' in log
        assert 'frontier-night/mods/Connected Frontier/romfs' in log
        assert 'frame rate target 30' in log and '[circle] HUD pipeline 0' in log
        assert 'frame rate target 60' not in log.split('frame rate target 30')[-1]
    if folder!=LIVE:
        for name,digest in build['sources'].items():assert sha(folder/'Source'/name)==digest,name
    live=audit(folder,area_one=(folder==LIVE))
    if folder==DEST/'Detour':
        # Negative fixture. Do not certify this run or remove the two
        # long gaps from its metrics. See verify_drift.validate_run.
        marker=live['movement']['marker']
        assert marker['sustained_over_1400']==2 and marker['longest_over_1400_ms']==955
        assert not marker['missing_owner_marker'] and live['movement']['paired']['samples']
        assert [r['first'] for r in live['recoveries'] if r['above']>5]==[3151,3259]
        assert live['damage']['damage']==live['damage']['guest_total']==live['damage']['loss']
        assert not live['damage']['missing']
        live['whole_hunt_drift_passed']=False
    else:
        validate_run(live)
        live['whole_hunt_drift_passed']=True
    live['height']=measured(folder)
    live['transitions']=transitions(folder)
    live['missed_edges']=missed_edges(folder,live['transitions'])
    live['flight']=flights(folder)
    live['draws']=draws(folder,live['flight'],live['damage']['start'])
    assert live['draws']['all']['fresh_draws'] and live['draws']['flight']['paired_actor_y']['count']
    assert live['flight']['windows'] and not live['flight']['unmatched_migrations']
    for w in live['flight']['windows']:
        route=w['route']
        assert route['within_corridor'] and route['forward_progress']
        m=w['migration']
        assert w['hp']['alive'] and w['actors']['samples'] and w['actors']['native_arrival']
        assert w['marker']['samples'] and w['guest']['first_arrival_marker']
        if route['name']=='5->2' or (folder==LIVE and route['name']=='2->1' and m['events']):
            if route['name']=='5->2':
                assert route['departure_in_area5_gate'] and route['landing_in_area2_gate']
            else:
                assert route['departure_in_area2_gate'] and route['landing_in_area1_gate']
                assert route['variant'] in ('boundary','valley')
                assert m['air'] and w['actors']['owner_arrival']
            assert m['ordered'] and m['air']>=3 and m['landings']==1
            assert w['landing']['confirmation'] and m['publication_matches']
            assert all(x['hp_match'] and x['action_match'] and
                       x['position_match'] for x in m['publication_matches'])
        else:
            assert ((route['name']=='2->1' and route['departure_in_area2_gate'] and route['landing_in_area1_gate'])
                    or (route['name']=='4->2' and route['departure_in_area4_gate'] and route['landing_in_west_area2_gate']))
            assert not m['events'] and not m['bridges']
    assert live['migration']['post_landing_ms']>=105000
    return live


def check_recovery(build):
    """A faint hid the first crossing. Keep the gap explicit in the report."""
    folder=DEST/'Recovery'
    assert read(folder/'Build.json')==build
    guest=(folder/'HunterB.txt').read_text(errors='replace').splitlines()
    for seat in ('HunterA','HunterB'):
        log=(folder/(seat+'.txt')).read_text(errors='replace')
        assert 'soar-test/engine_modules/CircularHUD/CircularHUD.dll' in log
        assert 'frame rate target 30' in log
    test=audit(folder)
    test['flight']=flights(folder)
    first,second=test['flight']['windows']
    assert first['route']['name']=='5->2' and not first['actors']['guest_draws']
    assert not first['direct']['samples'] and not first['marker']['samples']
    assert first['guest']['first_arrival_marker'] and not first['migration']['events']
    assert second['route']['name']=='4->2' and second['route']['within_corridor']
    assert second['actors']['native_arrival'] and second['actors']['samples']
    assert second['direct']['samples'] and not second['migration']['events']
    assert any('[emsync] slot 1, area 0' in l and first['start']<=l[1:13]<=first['end'] for l in guest)
    assert test['damage']['damage']==test['damage']['guest_total']==test['damage']['loss']
    assert not test['damage']['missing']
    test['transitions']=transitions(folder)
    test['draws']=draws(folder,test['flight'],test['damage']['start'])
    return test


def check_interrupted():
    """Preserve the reproducible loss of marker agreement during travel."""
    folder=DEST/'Interrupted'
    build=read(folder/'Build.json')
    for name,digest in build['sources'].items():assert sha(folder/'Source'/name)==digest
    for seat in ('HunterA','HunterB'):
        log=(folder/(seat+'.txt')).read_text(errors='replace')
        assert 'soar-test/engine_modules/CircularHUD/CircularHUD.dll' in log
    test=audit(folder)
    test['flight']=flights(folder)
    first,second=test['flight']['windows']
    assert first['route']['name']=='5->2' and first['migration']['air']==4
    assert first['migration']['landings']==0 and first['actors']['native_arrival_after_window']
    assert first['actors']['arrival_delay_ms']==616
    assert second['route']['name']=='2->1' and second['actors']['native_arrival']
    assert not test['damage']['missing']
    test['draws']=draws(folder,test['flight'],test['damage']['start'])
    return test


def trace_flight(folder):
    checks=[]
    held=[]
    for line in (folder/'HunterB.txt').read_text(errors='replace').splitlines():
        if '[glide-flight] ' in line:
            w=line.split()
            assert w[3::2]==['age','seen','match','repeat','move']
            n,age,seen,match,repeat,move=w[2::2]
            checks.append(dict(serial=int(n),age_ms=round(float(age)*1000,2),
                               on_path=bool(int(seen)),matched=bool(int(match)),
                               repeat=bool(int(repeat)),move=int(move)))
        elif '[glide-hold] ' in line:
            seq,age,gap=map(float,line.split()[2::2])
            assert 0<=age<=.0601 and seq not in held and gap>=11.95
            assert checks[-1]['repeat'] and checks[-1]['serial']==seq and checks[-1]['on_path']
            held.append(int(seq))
    assert checks and all(c['matched'] for c in checks if c['on_path'])
    assert len(held)==sum(c['repeat'] for c in checks)
    return dict(verified_on_path=sum(c['on_path'] for c in checks),
                extra_guest_ticks=held,checks=checks)


def check_late():
    """Pinned regression. The guest lost the ground match before takeoff."""
    folder=DEST/'Late'
    build=read(folder/'Build.json')
    for name,digest in build['sources'].items():
        assert sha(folder/'Source'/name)==digest
    for seat in ('HunterA','HunterB'):
        log=(folder/(seat+'.txt')).read_text(errors='replace')
        assert 'ridge-test/engine_modules/CircularHUD/CircularHUD.dll' in log
        assert 'frame rate target 30' in log
    result=audit(folder)
    result['whole_hunt_drift_passed']=False
    m=result['movement']['marker']
    assert m['sustained_over_1400']==2 and m['longest_over_1400_ms']==9923
    result['flight']=flights(folder)
    first,second=result['flight']['windows']
    assert first['route']['name']=='5->2' and not first['migration']['events']
    assert first['actors']['native_arrival'] is None
    assert first['actors']['late_native_arrival']['delay_ms']==4485
    assert second['route']['name']=='2->1' and second['route']['variant']=='parallel'
    assert second['actors']['arrival_delay_ms']==156 and not second['migration']['events']
    assert not result['damage']['missing'] and result['damage']['loss']==result['damage']['guest_total']
    result['draws']=draws(folder,result['flight'],result['damage']['start'])
    return result


def validate_final(live):
    """Both routes must be seen in the final hunt, independently of replay results."""
    windows=live['flight']['windows']
    measured=live['draws']['alignment']
    assert [(w['route']['name'],w['route']['variant']) for w in windows]==[
        ('5->2',None),('2->1','valley')]
    assert len(measured)==len(windows) and live['whole_hunt_drift_passed']
    assert live['migration']['landing']==len(windows) and not live['migration']['rewind']
    for w,m in zip(windows,measured):
        assert w['route']['name']==m['route'] and w['landing']['confirmation']
        assert w['hp']['constant'] and not w['hp']['migration_mismatches']
        assert w['actors']['owner_arrival'] and w['actors']['native_arrival']
        assert abs(m['landing_skew_ms'])<=100 and not w['guest']['after_window_high_markers']
        # Three coordinates logged to tenths on the guest and hundredths
        # on the owner. Keep every distinct update, including the worst.
        positions=m['applied_to_host_current']
        assert positions['count']==w['migration']['air']>=3 and positions['peak']<.10
    d=live['draws']['flight']
    original,displayed=d['packet']['to_host_actor'],d['displayed']['to_host_actor']
    assert original['count']==displayed['count']>=10
    assert displayed['mean']<original['mean'] and displayed['p95']<original['p95']
    assert d['displayed']['over_one_pixel_host']<d['packet']['over_one_pixel_host']


def verify():
    build=check_build()
    first=check_hunt(DEST/'First','glide')
    recovery=check_recovery(read(DEST/'Interrupted/Build.json'))
    interrupted=check_interrupted()
    detour=check_hunt(DEST/'Detour','crest')
    detour['path_confirmation']=trace_flight(DEST/'Detour')
    assert [w['route']['name'] for w in detour['flight']['windows']]==['5->2','2->1','2->1']
    assert [w['route']['variant'] for w in detour['flight']['windows'][1:]]==['boundary','valley']
    from verify_arrivals import replay as arrivals
    checks=arrivals()
    late=check_late()
    from verify_ground_hold import replay as ground_replay
    ground=ground_replay()
    live=check_hunt(LIVE,'gale')
    live['path_confirmation']=trace_flight(LIVE)
    validate_final(live)
    for name,run in [('First',first),('Recovery',recovery),('Interrupted',interrupted),('Detour',detour),('Late',late)]:
        (DEST/name/'Verification.json').write_text(json.dumps(run,indent=2,allow_nan=False)+'\n')
    for capture,which in [(first,'applied_to_host_previous'),(live,'applied_to_host_current')]:
        visits=[a for a in capture['draws']['alignment'] if a['route']=='5->2']
        assert visits and all(v[which]['count']>=3 and v[which]['median']<.2 for v in visits)
    return dict(build=build,tests=tests(),first=first,recovery=recovery,interrupted=interrupted,detour=detour,arrivals=checks,late=late,ground_replay=ground,live=live)

if __name__=='__main__':
    report=verify()
    (DEST/'Verification.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    live=report['live']
    print(live['migration'],live['damage'])
    for k in ('all','flight','other'):
        r=live['draws'][k]
        print(k,r['paired_actor_y'],r['packet']['to_host_actor'],r['displayed']['to_host_actor'])
