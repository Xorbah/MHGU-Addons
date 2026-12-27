"""Check the post-contact regression and every archived pilot from this build."""
from bisect import bisect_left
import json
import math

from field import HERE, ROOT
from glide_draws import read_draws
from pair_hits import integrate_chart, integrate_shader
from settle_draws import analyze
from verify_hop import read, sha, settle_release
from verify_landing import BASE, MODULE, ROM, check_hunt
from verify_settle import replay

DEST = BASE / 'Settle'


def check_build():
    import importlib.util
    source = DEST/'Reef/Source'
    spec = importlib.util.spec_from_file_location('reef_assembler',source/'pair_hits.py')
    reef = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(reef)
    info = read(DEST/'Reef/Build.json')
    previous = read(BASE/'Landing/Seventh/Build.json')
    prior = read(BASE/'Landing/Installed.json')
    installed = settle_release(prior)
    assert set(installed) == {'Day','Night'}
    stage, day, night = [ROOT/name for name in ('shoal-test', 'frontier', 'frontier-night')]
    assert set(info['sources']) == set(previous['sources']) | {'settle.h','runout.h'}
    for name, value in info['sources'].items():
        assert sha(source/name) == value, name
        if name not in ('pair_hits.py', 'local_pair.h', 'settle.h','runout.h'):
            assert previous['sources'][name] == value
    for name, fn, key in [('hud_src/combat.h', reef.integrate, 'combat'),
                          ('hud_src/hud.c', integrate_chart, 'chart'),
                          (MODULE+'/circular.frag', integrate_shader, 'shader')]:
        assert sha(stage/name) == info[key]
        assert (stage/name).read_text() == fn((day/name).read_text())
    for name in ['hud_src/CircularHUD.dll', MODULE+'/CircularHUD.dll']:
        assert sha(stage/name) == info['hud'] != previous['hud']
        assert sha(night/name) == installed['Night']['hud']
    binary = (stage/MODULE/'CircularHUD.dll').read_bytes()
    assert b'[runout-ground]' in binary and b'[settle-ground]' in binary and b'[test-delay]' not in binary
    for name, key in [('loc/arc/stage/map_com/m01.arc','collision'),
                      ('arc/stage/m01n/a01.arc','stage'),('loc/arc/quest/q0010106.arc','quest')]:
        assert sha(night/ROM/name) == info[key] == previous[key]
    for key in ('chart','shader'):
        assert previous[key] == info[key]
    assert previous['combat'] != info['combat']
    for label, base in [('Day', day), ('Night', night)]:
        for key, name in [('stream','frontier.bin'),('shader','circular.frag'),('hud','CircularHUD.dll')]:
            assert sha(base/MODULE/name) == installed[label][key]
        assert sha(base/'hud_src/combat.h') == installed[label]['combat']
    return info

def corrections(folder, flights):
    """Validate writes against host draws and the first guest draw after each write."""
    host, guest = [read_draws(folder/(name+'.txt')) for name in ('HunterA','HunterB')]
    times = [g.now for g in guest]
    by_id = {}
    for h in host:
        if h.serial:
            first = by_id.setdefault(h.serial,h)
            assert (first.published, first.epoch) == (h.published,h.epoch)
    checks, writes = {}, {}
    with (folder/'HunterB.txt').open(encoding='utf-8-sig', errors='replace') as stream:
        for line in stream:
            if '[settle-check]' in line:
                w = line.split()
                serial = int(w[2])
                assert w[3:13:2] == ['prev','stable','age','path','owner']
                assert w[13::4] == ['native','target','align'] and len(w)==23
                assert serial not in checks
                pos, target = list(map(float,w[14:17])), list(map(float,w[18:21]))
                checks[serial] = dict(serial=serial, previous=int(w[4]), stable=int(w[6]),
                    age_ms=round(1000*float(w[8]),3), path=int(w[10]), owner=int(w[12]),
                    native=pos, target=target, align=bool(int(w[22])),
                    horizontal=round(math.dist(pos[::2],target[::2]),3),
                    vertical=round(abs(pos[1]-target[1]),3))
            elif '[settle-ground]' in line:
                w = line.split()
                serial = int(w[2])
                assert w[3:10:2] == ['hp','gap','elapsed','at'] and len(w)==13
                assert serial not in writes and checks[serial]['align']
                writes[serial] = dict(hp=int(w[4]), gap=float(w[6]),
                    elapsed_ms=round(1000*float(w[8]),3), pos=list(map(float,w[10:13])))
    assert set(writes) == {s for s,c in checks.items() if c['align']}
    for serial, wr in writes.items():
        c = checks[serial]
        h, prev = by_id[serial], by_id[c['previous']]
        assert h.epoch == prev.epoch and h.hp == wr['hp'] == prev.hp > 0
        assert 1 <= serial-prev.serial <= 2 and 0 < h.published-prev.published <= .085001
        assert c['owner'] == c['path'] == 1 and c['stable'] in (2,3)
        assert 0 <= c['age_ms'] <= 50 and c['age_ms'] <= wr['elapsed_ms']
        assert 31.98 < c['horizontal'] <= 450.02 and c['vertical'] <= 100.02
        assert abs(math.dist(c['native'],c['target'])-wr['gap']) < .04
        assert math.dist(wr['pos'],h.actor) < .03 and wr['pos'] == c['target']
        assert math.dist(prev.actor,h.actor) <= 65.02
        match, = [f for f in flights if f['drop_serial'] and f['landing'] and
                  f['drop_serial'] <= prev.serial < serial < f['landing']['serial']]
        assert match['confirmation_status'] == 'verified' and match['landing_count'] == 1
        assert match['distinct_ground_updates'] >= 3
        now = h.published + wr['elapsed_ms']/1000
        g = guest[bisect_left(times, now)]
        assert g.epoch == h.epoch and g.hp == h.hp
        wr.update(route=match['route'], variant=match['variant'], landing=match['landing']['serial'],
                  draw_delay_ms=round(1000*(g.now-now),3), frame=g.frame, actor=list(g.actor),
                  error=round(math.dist(g.actor,wr['pos']),3), airborne=g.actor[1]>1800)
        c['write'] = wr
    return dict(checks=list(checks.values()), writes=len(writes))


def runout_draws(folder, flights):
    host, guest = [read_draws(folder/(name+'.txt')) for name in ('HunterA','HunterB')]
    times = [g.now for g in guest]
    by_id = {}
    for h in host:
        if h.serial:
            by_id.setdefault(h.serial,h)
    checks = []
    repeats = set()
    with (folder/'HunterB.txt').open(encoding='utf-8-sig',errors='replace') as stream:
        for line in stream:
            if '[runout-check]' in line:
                w = line.split()
                assert w[3:13:2] == ['prev','age','direct','path','owner']
                assert w[13::4] == ['native','target','kind'] and len(w) == 23
                pos, target = list(map(float,w[14:17])), list(map(float,w[18:21]))
                checks.append(dict(serial=int(w[2]), previous=int(w[4]), age_ms=round(1000*float(w[6]),3),
                    direct=int(w[8]), path=int(w[10]), owner=int(w[12]), native=pos, target=target,
                    kind=int(w[22]), horizontal=round(math.dist(pos[::2],target[::2]),3),
                    dy=round(pos[1]-target[1],3)))
            elif '[runout-ground]' in line:
                w = line.split()
                assert w[3:8:2] == ['hp','elapsed','at'] and w[11]=='kind' and len(w)==13
                c = checks[-1]
                s = c['serial']
                kind = c['kind']
                assert int(w[2])==s and kind==int(w[12]) and kind in (1,2) and 'write' not in c
                assert c['owner']==1 and 0<=c['age_ms']<=(50 if kind==1 else 60)
                assert 0<=s-c['previous']<=2
                if s==c['previous']:
                    assert kind==2 and s not in repeats
                    repeats.add(s)
                h, prev = by_id[s], by_id[c['previous']]
                elapsed = float(w[6])
                now = h.published+elapsed
                assert h.epoch==prev.epoch and 0<h.hp==prev.hp==int(w[4])
                assert 0<=h.published-prev.published<=.100001
                assert math.dist(prev.actor,h.actor)<=65.02 and math.dist(h.actor,c['target'])<.03
                assert list(map(float,w[8:11]))==c['target']
                match, = [f for f in flights if f['landing'] and f['drop_serial'] and
                    ((kind==1 and f['drop_serial']<s<f['landing']['serial']) or
                     (kind==2 and s>=f['landing']['serial'] and
                      0<=now-f['landing_qpc']<=1.26))]
                assert match['confirmation_status']=='verified' and match['landing_count']==1
                if kind==1:
                    assert c['path'] and c['dy']>=99.98
                else:
                    assert c['direct'] and now-match['landing_qpc']<=(1.26 if match['variant']=='parallel' else .26)
                if c['dy']>100.02 or kind==1:
                    assert match['variant']=='parallel' and c['dy']<=330.02 and c['horizontal']<=240.02
                    x,z = (c['native'][i]-c['target'][i] for i in (0,2))
                    assert x< -29.98 and z>-.02 and abs(z+.296*x)<30.02
                else:
                    assert abs(c['dy'])<=100.02
                assert 31.98<c['horizontal']<=450.02
                g = guest[bisect_left(times,now)]
                assert g.epoch==h.epoch and g.hp==h.hp
                c['write'] = dict(frame=g.frame, actor=list(g.actor), hp=g.hp,
                    error=round(math.dist(g.actor,c['target']),3), delay_ms=round(1000*(g.now-now),3),
                    after_landing_ms=round(1000*(now-match['landing_qpc']),3),
                    route=match['route'],variant=match['variant'])
    assert all(bool(c['kind'])==('write' in c) for c in checks)
    return dict(checks=checks, writes=sum(bool(c['kind']) for c in checks), repeats=sorted(repeats))


def landing_timing(row):
    """Separate presentation phase from excursions after the simulation has handled contact."""
    result = dict(route=row['route'], variant=row['variant'], arrival_ms=row['arrival_delay_ms'],
                  airborne_draws=row['extra_airborne_draws'], before_first_check=None,
                  after_first_check=None, first_check_qpc=None, first_check_after_publication_ms=None)
    drop = row['drop_publication']
    if not drop or row['extra_airborne_draws'] is None:
        return result
    check = next((c for c in row['touch_checks'] if c['serial']==drop['serial']), None)
    if not check or not check['owner_pose_verified']:
        return result
    now = drop['published']+check['age_ms']/1000
    assert all(d['epoch']==drop['epoch'] for d in row['extra_draws'])
    earlier = [d for d in row['extra_draws'] if d['qpc']<now-.00001]
    result.update(first_check_qpc=round(now,6), first_check_after_publication_ms=check['age_ms'],
                  before_first_check=len(earlier),after_first_check=len(row['extra_draws'])-len(earlier),
                  earlier_draws_ms=[round(1000*(d['qpc']-now),3) for d in earlier])
    return result


def sampled_hp(folder):
    """Disagreement episodes use independent samplers, including any final death lag."""
    import csv
    from glide_draws import metric
    totals = paired = different = 0
    spans = []
    active = None
    first = last = None
    with (folder/'observations.csv').open(newline='') as f:
        for row in csv.DictReader(f):
            totals += 1
            a,b = [float(row[k+'_time']) for k in ('host','guest')]
            hp,other = [int(row[k+'_monsterHP']) for k in ('host','guest')]
            if row['host_runs']!='1' or row['guest_runs']!='0':
                continue
            if first is None:
                first = min(a,b)
            paired += 1
            last = max(a,b)
            if hp != other:
                different += 1
                if active is None:
                    active = dict(start=min(a,b),from_hp=[hp,other],samples=0,
                                  peak_difference=0,peak_sampling_skew_ms=0)
                active['samples'] += 1
                active['peak_difference'] = max(active['peak_difference'],abs(hp-other))
                active['peak_sampling_skew_ms'] = max(active['peak_sampling_skew_ms'],round(1000*abs(a-b),3))
            elif active:
                active.update(first_equal=last,hp=hp,observed_ms=round(1000*(last-active['start']),3))
                spans.append(active)
                active = None
            if hp==other==0:
                break
    return dict(scope='Paired memory reads with original local ownership. Elapsed time from first '
                'observed mismatch through next equal reading includes sampling delay. These are '
                'not exact synchronization latencies. A missed packet requires a separate receipt audit.',
                total=totals,paired=paired,different=different,first_time=first,last_time=last,
                unresolved=active, episodes=spans,duration_ms=metric([s['observed_ms'] for s in spans]))

def check_trial(folder, build):
    h = check_hunt(folder, build, record_damage_gap=True)
    h['settling'] = corrections(folder, h['contact']['flights'])
    from settle_finish import analyze as finish
    h['outcome'] = finish(folder)
    ledger = h['outcome']['receipts']
    assert h['damage']['damage']==ledger['damage'] and h['damage']['loss']==ledger['observed_hp_loss']
    h['damage'].update(effective_damage=ledger['effective_damage'], overkill=ledger['overkill'],
                       raw_loss_minus_damage=ledger['raw_loss_minus_damage'], unreported=ledger['unexplained'])
    h['sampled_hp'] = sampled_hp(folder)
    h['native_landing'] = analyze(folder)
    h['presentation'] = [landing_timing(c) for c in h['contact']['flights']]
    h['runout'] = runout_draws(folder,h['contact']['flights'])
    return h


def verify():
    build = check_build()
    tests = replay()
    assert tests['policy'] == build['sources']['settle.h']
    assert len(tests['negative_tests']) == 36 and len(tests['flights']) == 9
    baseline = analyze(BASE/'Landing/Seventh')
    first = read(DEST/'Shoal/Build.json')
    assert first['hud'] != build['hud']
    for k in ('quest','collision','stage','chart','shader'):
        assert first[k] == build[k]
    for name,digest in first['sources'].items():
        assert sha(DEST/'Shoal/Source'/name) == digest
        if name not in ('local_pair.h','pair_hits.py','settle.h'):
            assert build['sources'][name] == digest
    assert sha(ROOT/'shoal-first/hud_src/combat.h') == first['combat']
    assert sha(ROOT/'shoal-first'/MODULE/'CircularHUD.dll') == first['hud']
    from verify_runout import replay as retest
    runout = retest()
    assert runout['policy'] == build['sources']['runout.h']
    assert len(runout['measured'])==7 and len(runout['negative_tests'])==30
    runs = {}
    for folder in sorted(DEST.iterdir()):
        if not folder.is_dir() or not (folder/'HunterA.txt').is_file():
            continue
        result = check_trial(folder, first if folder.name=='Shoal' else build)
        runs[folder.name] = result
        (folder/'Verification.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    assert runs
    return dict(build=build, first_build=first, runout=runout, tests=tests, baseline=baseline, trials=runs)


if __name__ == '__main__':
    report = verify()
    (DEST/'Verification.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    for name,h in report['trials'].items():
        print(name, h['damage'], h['migration'], h['whole_hunt_drift_passed'])
        print(h['settling'])
        for f in h['contact']['flights']:
            print(f['route'],f['variant'],f['contact_status'],f['arrival_delay_ms'],
                  f['extra_airborne_draws'],f['confirmation_status'])
