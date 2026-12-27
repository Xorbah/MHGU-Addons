"""Audit native actor draws, host publications and combat on one local test pair."""
from pathlib import Path
import csv
import math
import json
from verify_recovery import ground_events
from verify_duet_stall import replay as stall_replay

from field import HERE, ROOT
from glide_draws import read_draws, pair_draws, metric
from glide_flight import analyze as flights
from settle_draws import analyze as landings
from verify_ascent import replay
from verify_hop import read, sha
from duet_damage import audit
from build_duet import diagnostic, SRC, MODULE
from pair_hits import integrate

BASE=HERE.parents[1]/'Review/Expedition/Duet'


def builds():
    manifest=read(BASE/'Build.json')
    for k,v in {**manifest['sources'],**manifest['probes']}.items():
        assert sha(HERE/k)==v,k
    source=integrate(SRC.read_text())
    for role in ['test','release']:
        home=ROOT/('duet-'+role)
        code=source if role=='release' else diagnostic(source)
        assert (home/'hud_src/combat.h').read_text()==code
        assert sha(home/'hud_src/combat.h')==manifest[role]['combat']
        assert sha(home/'hud_src/CircularHUD.dll')==sha(home/MODULE/'CircularHUD.dll')==manifest[role]['hud']
        binary=(home/MODULE/'CircularHUD.dll').read_bytes()
        for tag in (b'[duet-contact]',b'[echo-shadow]',b'[duet-stall]',b'[echo-live]'):
            assert (tag in binary)==(role=='test')
        assert b'[flight-retry]' in binary and b'[flight-lift]' in binary
    return manifest


def _verified_extra_lift(index, n, armed, departures):
    """Accept a newer takeoff band only with the corresponding source and first guest draw."""
    d=next((d for d in departures if d['serial']==n),None)
    if not d or not (d['verified_lift'] and d['source_verified'] and d['armed']==armed):
        return False
    route=d['route']
    g=index.get(route['approach_serial'])
    h,a=index[n],index[n-1]
    if not g or g.serial>=a.serial or g.epoch!=a.epoch or g.epoch!=h.epoch or not g.hp==a.hp==h.hp:
        return False
    if math.dist(h.actor[::2],a.actor[::2])>.27 or math.dist(a.actor,g.actor)>320.02:
        return False
    dy=h.actor[1]-a.actor[1]
    age=h.published-g.published
    if 367.98<=dy<=375.02:
        return armed>=12 and .349998<=age<2.500002 and route['origin'] in ('area5','parallel')
    if 379.98<=dy<=390.02:
        x,y,z=g.actor
        west=math.hypot(x-32790,z+12280)<=300.02 and abs(y-830)<=105.02
        return (armed>=20 and .649998<=age<=1.600002 and
                (west or route['origin']=='southern_valley'))
    return False


def movement(folder, flight=None, *, departures=()):
    if flight is None:
        flight=flights(folder)
    host,guest=[read_draws(folder/(s+'.txt')) for s in ('HunterA','HunterB')]
    index={d.serial:d for d in host if d.serial}
    assert len({d.epoch for d in index.values()})==1
    def same_sample(g):
        h=index.get(g.serial)
        return (h and g.fresh and g.epoch and g.epoch==h.epoch and g.hp==h.hp and
                g.published==h.published and g.now>=h.published)
    used={}
    for g in guest:
        if same_sample(g):used.setdefault(g.serial,g)
    gd=(folder/'HunterB.txt').read_text(errors='replace').splitlines()
    lifts=[];retries=[];air=[];echoes=[];ground=[];qualified=[]
    for k,l in enumerate(gd):
        if '[flight-lift]' in l:
            v=l.split();n=int(v[2])
            if not int(v[4]):
                assert not int(v[12])
                continue
            h,g=index[n],used.get(n)
            assert abs(h.actor[1]-float(v[-1]))<.02
            prev=index.get(n-1)
            if int(v[12]):
                assert prev and int(v[4])==n-1 and int(v[6])>=3 and int(v[8])==int(v[10])==1
                ordinary=(334.98<=h.actor[1]-prev.actor[1]<=365.02 and
                          math.dist(h.actor[::2],prev.actor[::2])<=4.02)
                assert ordinary or _verified_extra_lift(index,n,int(v[6]),departures), ('unverified lift',n)
                assert abs(float(v[18])-h.actor[1])<.02
            lifts.append(dict(serial=n,previous=int(v[4]),armed=int(v[6]),on_path=int(v[8]),owner=int(v[10]),
                applied=bool(int(v[12])),native=float(v[14]),regular=float(v[16]),final=float(v[18]),target=h.actor[1],
                guest_draw=g.actor[1] if g else None,draw_error=round(abs(g.actor[1]-h.actor[1]),3) if g else None))
        if '[flight-retry]' in l:
            v=l.split();n=int(v[2])
            following=[]
            for line in gd[k+1:k+80]:
                if '[glide] ' in line or '[flight-retry]' in line:break
                if '[migration] air ' in line:following.append(int(line.split()[3]))
            retries.append(dict(serial=n,wait_ms=round(float(v[4])*1000,4),changed=bool(int(v[6])),
                            newer_air_before_draw=[j for j in following if j>n and j in used]))
        if '[migration] air ' in l:air.append(int(l.split()[3]))
        if '[echo-shadow]' in l and ' ready' not in l:echoes.append(l)
        if '[ground-echo]' in l:ground.append(l)
        if '[echo-live]' in l and (' armed 1' in l or ' approved 1' in l):qualified.append(l)
    windows=[];pairs=list(pair_draws(host,guest))
    for record in flight['windows']:
        rise=record['takeoff']['rise']
        confirmed=record['landing']['confirmation']
        start=rise and rise['serial'];n=confirmed and confirmed['serial']
        row=dict(route=record['route'],first_rise=start,landing=n,complete=False)
        windows.append(row)
        if not start or not n or n<=start:continue
        earliest=min((a for a in air if start<=a<n),default=None)
        hs=[h for h in host if start<=h.serial<=n]
        same=[(index[g.serial],g) for g in guest if start<=g.serial<=n and same_sample(g)]
        timed=[(h,g) for h,g in pairs if start<=h.serial<=n and h.epoch==g.epoch]
        row.update(first_air=earliest,complete=bool(earliest and same),host_draws=len(hs),
            guest_serials=len({g.serial for h,g in same}),same_publication=metric([abs(h.actor[1]-g.actor[1]) for h,g in same]),
            within_10ms=metric([abs(h.actor[1]-g.actor[1]) for h,g in timed]),
            large_time_pairs=[dict(host=h.serial,guest=g.serial,dt_ms=round((g.now-h.now)*1000,3),dy=round(abs(h.actor[1]-g.actor[1]),3))
                              for h,g in timed if abs(h.actor[1]-g.actor[1])>100])
    return dict(lifts=lifts,retries=retries,air_updates=len(air),windows=windows,
                shadow=echoes,natural=ground,natural_checks=qualified)



def shadow_events(folder,lines):
    """A probe tests a copy of the live history. It cannot move the actor."""
    if not lines:return []
    host={d.serial:d for d in read_draws(folder/'HunterA.txt') if d.serial}
    def value(words,k):
        return words[words.index(k)+1]
    def point(words,k):
        i=words.index(k)+1
        return tuple(map(float,words[i:i+3]))
    trials={}
    for line in lines:
        t=line.split();event=t[2];n=int(t[3])
        if event=='cancel':
            trials[int(value(t,'first'))].update(cancelled=n)
            continue
        h=host[n]
        assert h.epoch==int(value(t,'epoch')) and abs(h.published-float(value(t,'tx')))<.000002
        assert math.dist(h.actor,point(t,'target'))<.03
        if event=='start':
            old=host[int(value(t,'source'))]
            assert int(value(t,'premature'))==0
            assert old.hp==h.hp==int(value(t,'hp')) and old.epoch==h.epoch
            assert math.dist(old.actor,point(t,'input'))<.03
            dt=h.published-old.published
            gap=math.dist(h.actor,old.actor)
            assert 1.249998<=dt<=6.000002 and 1399.97<=gap<=2900.03
            trials[n]=dict(start=n,source=old.serial,age=round(dt,5),gap=round(gap,2),hp=h.hp,
                action=int(value(t,'action')),begin=float(value(t,'now')))
        elif event=='finish':
            trial=trials[int(value(t,'initial'))]
            approval=int(value(t,'approved'))
            assert not int(value(t,'withheld'))
            delay=round((float(value(t,'now'))-trial['begin'])*1000,3)
            if approval:
                assert n==trial['start']+1 and 14.998<=delay<=80.002 and h.hp==trial['hp']
                assert trial['action']==int(value(t,'action')) and int(value(t,'direct'))==int(value(t,'owner'))==1
            trial.update(finish=n,approved=bool(approval),control_approved=False,delay_ms=delay)
        else:raise ValueError(event)
    return list(trials.values())


def verify():
    build=builds()
    checks=read(BASE/'Checks.json')
    assert checks['build']==build
    assert checks['ascent']==replay() and checks['stall']==stall_replay()
    folder=BASE/'Live'
    logs={}
    for seat in ('HunterA','HunterB'):
        path=folder/(seat+'.txt')
        raw=path.read_text(errors='replace')
        commands=(folder/seat/'input.txt').read_text(errors='replace').splitlines()
        assert 'duet-test/engine_modules/CircularHUD/CircularHUD.dll' in raw and '/pond-night/mods/' in raw
        assert '[exit] code 0' in raw and '[duet-contact]' in raw
        assert [s for s in commands if s.startswith('fps ')][-1]=='fps 30'
        assert not any(s.startswith(('poke ','teleport ','warp ','freeze ')) for s in commands)
        logs[seat]=dict(trace=sha(path),input=sha(folder/seat/'input.txt'),clean_exit=True)
    flight=flights(folder)
    landing=landings(folder)
    m=movement(folder,flight)
    damage=audit(folder)
    assert all(damage[k]['two_hunters'] and damage[k]['ready'] for k in ['host','guest'])
    ground=ground_events(folder)
    ground['shadow']=shadow_events(folder,m['shadow'])
    assert len(m['natural'])==len(ground['commits'])
    paths=sorted((folder/'HunterA').glob('Return*.csv'))
    sessions=[]
    for path in paths:
        with path.open() as stream:
            rows=list(csv.DictReader(stream))
        sessions.append(dict(input=path.name,rows=len(rows),blade_presses=sum('X ' in r['host'] for r in rows),
            shots_requested=sum('A ' in r['guest'] for r in rows),same_sample_requests=sum(
                'X ' in r['host'] and 'A ' in r['guest'] for r in rows)))
    return dict(build=build,checks=checks,logs=logs,controls=sessions,
                flight=flight,landings=landing,movement=m,ground=ground,damage=damage)




def validate(result):
    """Regression checks for the archived Duet trial, including its gaps in coverage."""
    from duet_context import check
    timing=check(BASE,result)
    r=result['damage']
    h=r['health']
    assert not r['issues'] and not r['unverified_displays'] and h['reconciled']
    assert h['owner_events']==h['received']==274 and not h['missing'] and not h['wrong']
    assert h['start']-h['end']==h['damage']==h['guest_total']==990 and h['end']==410
    for source,checked in [('owner_melee','owner_melee_with_contact_and_receipt'),
                           ('guest_reports','guest_shots_with_contact_and_receipt')]:
        assert r['attribution'][source]==r['attribution'][checked]
    overlap=r['overlap']
    assert overlap['corroborated_pairs']==overlap['both_contacts_within_100ms']==7
    assert overlap['shared_draw_intervals']==1 and overlap['best']['draw_hp']['both_match']
    assert timing['stall']['sequence']==97 and timing['stall']['amount']==7
    assert timing['stall']['estimated_common_windows'] and r['stalls']['credit_cancellations']
    assert timing['both_in_patch']==7 and timing['corroborated_in_patch']==0
    m=result['movement']
    lift,=m['lifts']
    window,=m['windows']
    assert window['complete'] and window['first_rise']==lift['serial'] and lift['applied']
    assert lift['draw_error']==0 and lift['target']-lift['regular']>200
    assert window['same_publication']['count']==63 and window['same_publication']['peak']<1
    assert window['within_10ms']['count']==13 and window['within_10ms']['peak']==0
    assert not m['retries'] and not result['landings']['missing_ground']
    landing,=result['landings']['flights']
    assert landing['confirmation_status']=='verified' and not landing['extra_airborne_draws']
    assert landing['guest']['jump_count']==0 and landing['guest']['step_metrics']['vertical']['peak']<1
    ground=result['ground']
    assert not ground['commits'] and not ground['starts'] and not m['natural_checks']
    assert len(ground['shadow'])==3 and all(t['approved'] and not t['control_approved'] for t in ground['shadow'])
    return timing


if __name__=='__main__':
    result=verify()
    timing=validate(result)
    (BASE/'Combat timing.json').write_text(json.dumps(timing,indent=2,allow_nan=False)+'\n')
    (BASE/'Verification.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    print('Live damage', result['damage']['health'])
    print('Overlaps',result['damage']['overlap']['corroborated_pairs'])
    print('Stall',result['damage']['stalls']['confirmations'])
    print('Ground',result['ground'])
    for w in result['movement']['windows']:
        print(w['route']['name'],w.get('within_10ms'),w.get('same_publication'))
