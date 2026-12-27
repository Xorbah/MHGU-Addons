"""Replay short height transitions and audit both clients of the local night trial."""
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

from field import ROOT
from drift_metrics import _read, _delta
from height_metrics import assess_height
from verify_drift import audit, validate_run

HERE=Path(__file__).resolve().parent
BASE=HERE.parents[1]/'Review/Expedition'
DEST=BASE/'Airborne'
PRIOR=BASE/'Height/Local'


def read(path):
    return json.loads(path.read_text())


def sha(path):
    with path.open('rb') as fp:
        return hashlib.file_digest(fp,'sha256').hexdigest()


def pool_integrate(source):
    """Reassemble the Pool capture from its own verified inputs."""
    from runpy import run_path
    pool=BASE/'Recovery/Pool'
    files=read(pool/'Build.json')['sources']
    archived=pool/'Source'
    assert set(files)=={p.name for p in archived.iterdir() if p.is_file()}
    for name,digest in files.items():
        assert sha(archived/name)==digest,name
    return run_path(str(archived/'pair_hits.py'))['integrate'](source)


def duet_release(previous):
    """Only the clean Duet release may supersede the installed Pool HUD."""
    from verify_duet import builds
    build=builds()
    pool=read(BASE/'Recovery/Pool/Build.json')
    assert set(build['sources'])==set(pool['sources'])|{'ascent.h'}
    assert set(build['probes'])=={'build_duet.py','duet_echo.py','duet_stall.py'}
    for name,digest in pool['sources'].items():
        if name not in ('local_pair.h','pair_hits.py'):
            assert build['sources'][name]==digest,name
    release=build['release']
    assert set(release)==set(build['test'])=={'hud','combat'}
    for key in release:
        assert release[key]!=build['test'][key] and release[key]!=previous['Night'][key]
    installed=read(BASE/'Duet/Installed.json')
    assert installed==dict(previous,Night=dict(previous['Night'],**release))
    return installed


def settle_release(landing):
    """Keep the staged build separate from the currently installed pair."""
    build=BASE/'Settle/Reef/Build.json'
    installed=BASE/'Settle/Installed.json'
    active=landing
    files=(('engine_modules/CircularHUD/CircularHUD.dll','hud'),
           ('hud_src/CircularHUD.dll','hud'),('hud_src/combat.h','combat'))
    if build.exists():
        previous=read(BASE/'Landing/Seventh/Build.json')
        info=read(build)
        for key in ('stage','collision','quest','shader','chart'):
            assert info[key]==previous[key],key
        for name,key in files:
            assert sha(ROOT/'shoal-test'/name)==info[key]!=previous[key],name
        if installed.exists():
            assert all(landing['Night'][k]==previous[k] for k in ('hud','combat'))
            active=read(installed)
            assert active==dict(landing,Night=dict(landing['Night'],hud=info['hud'],combat=info['combat']))
    else:
        assert not installed.exists()
    recovery=BASE/'Recovery/Installed.json'
    if recovery.exists():
        current=read(BASE/'Recovery/Pool/Build.json')
        active=read(recovery)
        assert active==dict(landing,Night=dict(landing['Night'],hud=current['hud'],combat=current['combat']))
        for name,key in files:
            assert sha(ROOT/'echo-test'/name)==current[key]
    if (BASE/'Duet/Installed.json').exists():
        assert recovery.exists()
        active=duet_release(active)
    for name,key in files:
        assert sha(ROOT/'frontier-night'/name)==active['Night'][key],name
    return active


def replay():
    host=_read(PRIOR/'HunterA.txt','sent')[1]
    guest=_read(PRIOR/'HunterB.txt','used')[1]
    samples=[]
    for key,(at,hp,p,native) in guest.items():
        if not 0<=_delta(at,host[key][0])<=50 or abs(p[1]-native[1])<=100:continue
        prev=host[key-1][2]
        if abs(p[1]-prev[1])<110:continue
        # Earlier guest markers can already include a partial correction.
        # The largest mismatch had no such adjustment when displayed.
        old=native[1] if key==4242 else prev[1]
        samples.append(dict(marker=key,from_y=old,to_y=p[1],dx=native[0]-p[0],dz=native[2]-p[2]))
    assert [s['marker'] for s in samples]==[2382,3897,4068,4242,4301,4569]
    data=''.join(' '.join(str(v) for v in r.values())+'\n' for r in samples)
    zig=ROOT.parent/'windows-tools/ziglang/zig.exe'
    with tempfile.TemporaryDirectory(dir=ROOT) as temp:
        exe=Path(temp)/'hop.exe'
        source=(HERE/'local_pair.h').read_text()
        dispatch=source[source.index('static void local_after_collision('):source.index('static void local_follow(')]
        (Path(temp)/'phase.h').write_text(dispatch)
        subprocess.run([str(zig),'cc','-std=c11','-O0','-UNDEBUG','-Wall','-Wextra','-Werror','-I',temp,
                        str(HERE/'test_hop.c'),'-o',str(exe)],check=True,cwd=ROOT)
        rows=subprocess.run([str(exe)],input=data,text=True,check=True,stdout=subprocess.PIPE).stdout.splitlines()
    assert len(rows)==len(samples)
    for r,line in zip(samples,rows):
        key,gap,base,new=map(float,line.split())
        assert key==r['marker'] and gap==abs(r['from_y']-r['to_y']) and new==0 and base>0
        r.update(initial=gap,ordinary_remaining=base,transition_remaining=new)
    return dict(scope='Controlled one-tick tests with recorded heights and horizontal offsets. '
        'The update is available at the guest tick. Timing and animation are simulated. '
        'C tests cover the late second jump at 4302 and two native landing replays at 7258 and 7259.',
        cases=samples,policy=sha(HERE/'hop.h'),test=sha(HERE/'test_hop.c'))


def transitions(folder):
    # The ordinary step budget is checked by verify_drift. Independently
    # account for every vertical override, including skipped owner serials.
    source={}
    for text in (folder/'HunterA.txt').read_text(errors='replace').splitlines():
        if '[hop-source]' not in text:continue
        words=text.split()
        seq=int(words[2])
        assert seq not in source
        source[seq]=dict(serial=seq,time=words[0],action=int(words[4]),
                         before=float(words[6]),after=float(words[8]),hp=int(words[13]))
    decisions=[]
    for text in (folder/'HunterB.txt').read_text(errors='replace').splitlines():
        if '[hop-check]' not in text:continue
        w=text.split()
        assert w[3::2]==['action','kind','age','step','y','regular','final','owner','xz','match','hp','owner']
        seq=int(w[2])
        action,kind=map(int,w[4:7:2])
        age,step,y,base,final,owner,xz=map(float,w[8:21:2])
        match,hp,host_hp=map(int,w[22::2])
        assert kind in (0,1,2,3,4)
        if kind:
            assert action!=0x6402 and hp==host_hp and hp>0 and match
            assert 0<=age<=.0501 and xz<=210.01 and abs(y-owner)<=(445.01 if kind==4 else 355.01)
            assert abs(owner-final)<.011
            if kind==1:
                assert 110-.01<=abs(step)<=355.01 and step*(owner-y)>0.
                assert abs(owner-y-step)<=85.02
            elif kind==4:
                assert action==0x1e02 and 44.99<=step<=85.01 and y<owner
            else:
                assert abs(step)<=45.01
            if seq in source:
                ref=source[seq]
                assert ref['hp']==hp and ref['action']==action and ref['after']==owner
        else:
            assert base==final
        decisions.append(dict(serial=seq,time=w[0],kind=kind,age_ms=round(1000*age,2),
            action=action,owner_step=step,native=y,ordinary=base,final=final,owner=owner,
            horizontal=xz,health=hp,owner_health=host_hp,confirmed=bool(match)))
    applied=[d for d in decisions if d['kind']]
    assert len({d['serial'] for d in applied})==len(applied)
    def peak(rows,key):
        return round(max((abs(d[key]-d['owner']) for d in rows),default=0),2)
    return dict(scope='Owner updates of at least 90 vertical units. Guest log includes '
                'ordinary accepted steps with a 90-unit vertical gap or host change and all overrides. '
                'Ordinary and final refer to one game tick before the transform is committed.',
                owner_steps=len(source),observed=len(decisions),applied=len(applied),
                rises=sum(d['kind']==1 and d['owner_step']>0 for d in applied),
                drops=sum(d['kind']==1 and d['owner_step']<0 for d in applied),
                echoes=sum(d['kind']==2 for d in applied),
                restored=sum(d['kind']==3 for d in applied),
                **({'climbing':sum(d['kind']==4 for d in applied)} if any(d['kind']==4 for d in applied) else {}),
                largest_before=peak(applied,'native'),ordinary_remaining=peak(applied,'ordinary'),
                final_remaining=peak(applied,'final'),all_remaining=peak(decisions,'final'),
                sources=list(source.values()),checks=decisions)


def measured(folder):
    from hop_reads import analyze
    metrics=assess_height(folder)
    raw=analyze(folder)
    assert raw['samples'] and raw['max_skew_ms']==10
    raw.pop('observations')
    return dict(marker=metrics['marker'],paired=metrics['paired'],direct=raw,
                owner_vertical_steps=metrics['owner_vertical_steps'])


def partition_flights(folder,events):
    # Keep the full metrics. In addition, split out the long scripted move
    # by its action ID and landing log, never by the magnitude of the error.
    from drift_metrics import _ms
    from hop_reads import analyze
    sent=_read(folder/'HunterA.txt','sent')[1]
    used=_read(folder/'HunterB.txt','used')[1]
    start=next(iter(sent.values()))[1]
    actions=[r for r in events['sources'] if r['action']==0x6402]
    windows=[]
    def stamp(t):return _ms(t if t.startswith('[') else '['+t+']')
    for line in (folder/'HunterB.txt').read_text(errors='replace').splitlines():
        if '[migration] landing ' not in line:continue
        end=_ms(line)
        hits=[r for r in actions if 0<=_delta(end,stamp(r['time']))<=8000]
        if not hits:raise ValueError('Unmatched landing')
        windows.append((stamp(hits[0]['time'])-100,end+100))
    def flight(t):return any(_delta(t,a)>=0 and _delta(b,t)>=0 for a,b in windows)
    groups={'travel':{'marker':[],'direct':[]},'other':{'marker':[],'direct':[]}}
    def group(t):return groups['travel' if flight(t) else 'other']
    for seq,(at,hp,p,native) in used.items():
        if not 0<hp<start or seq not in sent:continue
        tx=sent[seq][0]
        if not 0<=_delta(at,tx)<=50:continue
        group(tx)['marker'].append(abs(p[1]-native[1]))
    for r in analyze(folder)['observations']:
        group(stamp(r['host_timestamp']))['direct'].append(r['vertical'])
    def summary(vals):
        return dict(samples=len(vals),peak=max(vals,default=None),over_100=sum(v>100 for v in vals))
    for g in groups.values():
        for n in g:g[n]=summary(g[n])
    return dict(scope='All eligible readings. Travel starts 100 ms before the first rapid height change '
                'in action 0x6402 and ends 100 ms after the confirmed landing. No error threshold is used '
                'to assign a reading. Direct uses mutually nearest complete game reads within 10 ms.',
                windows=windows,**groups)


def marker_context(folder,events):
    """Match large display differences to the same host publication, where possible."""
    from drift_metrics import _ms
    sent=_read(folder/'HunterA.txt','sent')[1]
    guest=_read(folder/'HunterB.txt','used')[1]
    starting_hp=next(iter(sent.values()))[1]
    by_serial={r['serial']:r for r in events['checks']}
    out=[]
    for key,(at,hp,pos,native) in guest.items():
        if key not in sent or not 0<hp<starting_hp or abs(pos[1]-native[1])<=100:continue
        tx=sent[key][0]
        if not 0<=_delta(at,tx)<=50:continue
        row=dict(marker=key,difference=abs(pos[1]-native[1]),marker_age_ms=_delta(at,tx))
        candidates=[s for s in events['sources'] if abs(_delta(_ms(s['time']),tx))<=4
                    and abs(s['after']-pos[1])<=.51 and s['hp']==hp]
        if len(candidates)==1:
            source=candidates[0]
            row['serial']=source['serial']
            check=by_serial.get(source['serial'])
            if check and check['owner']==source['after']:
                row.update(check_relative_to_display_ms=_delta(_ms(check['time']),at),
                           height_gap_after_collision=round(abs(check['final']-check['owner']),3))
        out.append(row)
    return out


def verify(folder):
    current=read(folder/'Build.json')
    previous=read(PRIOR/'Build.json')
    assert all(current[k]==previous[k] for k in ('collision','stage','quest','shader'))
    assert all(current[k]!=previous[k] for k in ('combat','hud'))
    for name in ('HunterA','HunterB'):
        log=(folder/(name+'.txt')).read_text(errors='replace')
        assert 'frontier-night/mods/Connected Frontier/romfs' in log
        profile={'First':'hop-test','Timing':'lift-test','Local':'arcstep-test'}[folder.name]
        assert profile+'/engine_modules/CircularHUD/CircularHUD.dll' in log
    result=audit(folder)
    validate_run(result)
    # replica-check is emitted immediately after the ordinary step. The hop
    # policy can replace its vertical component before either copy is written.
    result['corrections']['scope']='Ordinary movement budget before the optional height adjustment. See transitions for final height.'
    result['height']=measured(folder)
    result['transitions']=transitions(folder)
    result['segments']=partition_flights(folder,result['transitions'])
    result['marker_context']=marker_context(folder,result['transitions'])
    assert len(result['marker_context'])==result['height']['marker']['vertical']['over_100']
    for name in ('marker','direct'):
        assert sum(result['segments'][k][name]['samples'] for k in ('other','travel'))==result['height'][name]['vertical']['samples']
    for name in ('marker','paired'):
        assert result['height'][name]['vertical']['samples']==result['movement'][name]['samples']
    assert result['transitions']['applied'] and result['transitions']['final_remaining']==0
    assert result['transitions']['owner_steps'] and not result['damage']['missing']
    previous_height=measured(PRIOR)
    assert previous_height['marker']['vertical']['max']==293
    assert 291<previous_height['direct']['vertical']['max']<292
    installed=DEST/'Installed.json'
    if folder.name in ('First','Timing'):
        return dict(build=current,current=result,
                    sources={n:sha(folder/'Source'/n) for n in ('hop.h','local_pair.h','pair_hits.py')})
    if installed.exists():
        from verify_night import release
        active=release()
        manifest=read(installed)
        assert manifest['Day']==read(BASE/'Height/Installed.json')['Day']
        for k in ('hud','combat','collision','stage','shader'):
            assert current[k]==manifest['Night'][k]
        # Once superseded, check both the preserved release and the new active build.
        successor=BASE/'Glide/Installed.json'
        if successor.exists():
            live=read(successor)
            assert live['Day']==manifest['Day']
            for k in ('stage','collision','stream','quests'):
                assert live['Night'][k]==manifest['Night'][k]
            assert live['Night']['hud']==read(BASE/'Glide/Live/Build.json')['hud']
            manifest=live
            landing=BASE/'Landing/Installed.json'
            if landing.exists():
                newer=read(landing)
                assert newer['Day']==manifest['Day']
                for k in ('stage','collision','stream','quests','shader','chart'):
                    assert newer['Night'][k]==manifest['Night'][k]
                assert any(all(newer['Night'][k]==build[k] for k in ('hud','combat'))
                           for build in (read(BASE/'Landing'/v/'Build.json') for v in ('Third','Seventh')))
                manifest=settle_release(newer)
        else:
            assert current['hud']==active['m01n']['hud'] and current['combat']==active['m01n']['combat_source']
        assert active['m01n']['quests'][10106]==current['quest']
        for label,key,home in [('Day','m01d','frontier'),('Night','m01n','frontier-night')]:
            for name,field in [('stage','archive'),('collision','collision'),('hud','hud'),('combat','combat_source')]:
                assert manifest[label][name]==active[key][field]
            for name,filename in [('stream','frontier.bin'),('shader','circular.frag')]:
                assert manifest[label][name]==sha(ROOT/home/'engine_modules/CircularHUD'/filename)
    return dict(build=current,current=result,previous=previous_height,
                sources={n:sha(folder/'Source'/n) for n in ('hop.h','local_pair.h','pair_hits.py','replica.h','migration.h','rollback.h')})


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--replay-only',action='store_true')
    args=parser.parse_args()
    DEST.mkdir(exist_ok=True)
    result=replay()
    (DEST/'Replay.json').write_text(json.dumps(result,indent=2)+'\n')
    print('Transition checks',[(r['marker'],r['ordinary_remaining'],r['transition_remaining']) for r in result['cases']])
    if not args.replay_only:
        first=verify(DEST/'First')
        (DEST/'First/Verification.json').write_text(json.dumps(first,indent=2,allow_nan=False)+'\n')
        timing=verify(DEST/'Timing')
        (DEST/'Timing/Verification.json').write_text(json.dumps(timing,indent=2,allow_nan=False)+'\n')
        report=verify(DEST/'Local')
        (DEST/'Verification.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
        trial=report['current']
        print('Guest corrections',{k:v for k,v in trial['transitions'].items() if k not in ('scope','sources','checks')})
        for name in ('marker','paired','direct'):
            print(name,{k:trial['height'][name]['vertical'][k] for k in ('samples','median','p95','p99','max','over_100')})
        print(trial['segments'])
        print(trial['damage'])
