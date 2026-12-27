"""Audit both installed Expeditions and the saved night tour, walk and recovery."""
import csv
import hashlib
import json
import math
from itertools import groupby
from pathlib import Path
import re

from field import HERE, ROOT

BASE = HERE.parents[1] / 'Review/Expedition/Nightfall'
DISPLAY = Path('engine_modules/CircularHUD')
ROM = Path('mods/Connected Frontier/romfs/nativeNX')
MAP_FILE = ROM / 'loc/arc/stage/map_com/m01.arc'


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def release():
    result = {}
    for variant, home, folder, expected in [
        ('m01d', ROOT / 'frontier', BASE / 'Day', [201, 206, 10101]),
        ('m01n', ROOT / 'frontier-night', BASE, [303, 723, 10106])
    ]:
        scan = read(folder / 'Sightlines.json')
        checks = read((BASE.parent if variant == 'm01d' else BASE) / 'Archive checks.json')
        assert checks['stage'] == variant and checks['quests'] == expected
        assert checks['links'] == scan['links'] == 18 and checks['supported_ends'] == 36
        assert checks['rooms'] == len(scan['native']) == 12
        assert not any(scan['totals'].values()) and not scan['isolated_high_faces']
        assert sha(home / ROM / 'arc/stage' / variant / 'a01.arc') == checks['sha256'] == scan['sha256']
        assert sha(home / MAP_FILE) == checks['map_sha256']
        assert sha(home / DISPLAY / 'frontier.bin') == checks['stream']['sha256']
        assert read(home / 'stream.json') == checks['stream']
        assert read(home / 'routes.json') == read(BASE.parent / 'Routes.json')
        cfg = (home / 'mhgurecomp.ini').read_text().splitlines()
        assert 'Server = Off' in cfg and ('SaveLocation = ' + (home / 'save').as_posix()) in cfg
        assert (home / 'save/save_0/system').is_file()
        result[variant] = dict(archive=checks['sha256'], collision=checks['map_sha256'],
                               hud=sha(home / DISPLAY / 'CircularHUD.dll'),
                               hud_source=sha(home / 'hud_src/hud.c'),
                               textures=checks['stream']['entries'],
                               quests={q: sha(home / ROM / f'loc/arc/quest/q{q:07}.arc') for q in expected})
    # PE headers include the link time. Compare the generated source on rebuild.
    assert result['m01d']['collision'] == result['m01n']['collision']
    from pair_hits import integrate, integrate_chart, integrate_shader
    if (BASE.parent/'Recovery/Installed.json').exists() or (BASE.parent/'Duet/Installed.json').exists():
        from verify_hop import pool_integrate, settle_release
        settle_release(read(BASE.parent/'Landing/Installed.json'))
        if not (BASE.parent/'Duet/Installed.json').exists():
            integrate = pool_integrate
    assert (ROOT / 'frontier-night/hud_src/hud.c').read_text() == integrate_chart((ROOT / 'frontier/hud_src/hud.c').read_text())
    day = ROOT / 'frontier/hud_src/combat.h'
    night = ROOT / 'frontier-night/hud_src/combat.h'
    assert night.read_text() == integrate(day.read_text())
    shader=DISPLAY/'circular.frag'
    assert (ROOT/'frontier-night'/shader).read_text()==integrate_shader((ROOT/'frontier'/shader).read_text())
    for variant, name in [('m01d', 'frontier'), ('m01n', 'frontier-night')]:
        assert result[variant]['hud'] == sha(ROOT / name / 'hud_src/CircularHUD.dll')
        result[variant]['combat_source'] = sha(ROOT / name / 'hud_src/combat.h')
    earlier = read(BASE.parent / 'Polish/Installed files.json')
    assert result['m01d']['hud_source'] == earlier['hud_src/hud.c']
    assert read(BASE / 'Day/Previous sightlines.json')['sha256'] == earlier[(ROM / 'arc/stage/m01d/a01.arc').as_posix()]
    return result


def session(name, quest):
    folder = BASE / name
    log = (folder / 'Session.txt').read_text()
    commands = (folder / 'input.txt').read_text().splitlines()
    assert all(re.fullmatch(r'(?:[ABXRY]|ZL|DOWN|UP|LEFT|RIGHT|STICK_[A-Z]+|shot|fps|frame|peek|sdlquit)(?: [^\n]+)?', cmd)
               for cmd in commands if cmd.strip())
    assert f'ordered quest {quest}, departing' in log
    assert '[terrain] opened 405 field textures' in log and 'context: hunt' in log
    assert '[exit] code 0' in log
    return log


def samples(path):
    with path.open(newline='') as fp:
        traces = list(csv.DictReader(fp))
    assert traces
    assert all(r['room'] == r['monsterRoom'] == '1' for r in traces)
    assert all(int(a['frame']) <= int(b['frame']) for a, b in zip(traces, traces[1:]))
    return traces


def audit():
    tour = session('Tour', 723)
    assert tour.rindex('context: town') > tour.rindex('context: hunt')
    for tag in ['TourTicket', 'TourDelivered', 'TourRewards', 'TourReport', 'AfterResults']:
        assert (BASE / 'Tour' / f'{tag}.png').stat().st_size > 10000
    log = session('Hunt', 303)
    route = samples(BASE / 'Hunt/Midnight.csv')
    fight = samples(BASE / 'Hunt/fight.csv')
    assert all(int(r['hp']) > 0 for r in route)
    coords = [tuple(float(r[x]) for x in 'xyz') for r in route]
    assert math.dist(coords[0], (-2738., 385., 8518.)) < 2
    assert math.dist(coords[-1], (29900., -418., 19800.)) < 230
    steps = max(math.dist(a, b) for a, b in zip(coords, coords[1:]))
    assert steps < 650, steps
    states = re.findall(r'\[field\] \d+ hunter (\d+) .*?monster (-?\d+)', log)
    def changes(idx):
        return [region for region, _ in groupby(int(p[idx]) for p in states if int(p[idx]) >= 0)]
    assert changes(0) == [0, 1, 2, 3, 0] and changes(1) == [3, 2, 3]
    assert 'hp 0.000' in log and 'hp 1.000' in log.split('hp 0.000')[-1]
    assert 'hunter 0 -2738 385 8518 monster 3' in log.split('hp 0.000')[-1]
    assert int(fight[-1]['hp']) == 0 and 0 < int(fight[-1]['monsterHP']) < int(fight[0]['monsterHP'])
    hits = re.findall(r'\[damage\] melee (\d+)', log)
    assert hits
    detail = [tuple(map(int, m)) for m in re.findall(r'loaded (\d+), reused \d+, released (\d+), detail bytes (\d+)', log)]
    assert detail and max(m[2] for m in detail) <= 100 * 1024 * 1024 and detail[-1][1] > 0
    return dict(tour=dict(quest=723, returned_to_village=True, evidence='Tour/TourReport.png'),
                hunt=dict(quest=303, hunter=changes(0), monster=changes(1), walk_samples=len(route),
                          combat_samples=len(fight), room=1, largest_step=round(steps, 2),
                          melee_hits=len(hits), damage=sum(map(int, hits)), camp_recovery=True,
                          textures_loaded=detail[-1][0], textures_released=detail[-1][1]))



def solo_clear():
    log = session('Repeat', 303)
    run = samples(BASE / 'Repeat/Outbound.csv')
    fight = samples(BASE / 'Repeat/fight.csv')
    assert int(run[0]['monsterHP']) == 1720 and int(fight[-1]['monsterHP']) == 0
    assert all(int(row['hp']) > 0 for row in run + fight)
    assert log.rindex('context: town') > log.rindex('context: hunt')
    assert re.search(r'\[field\] \d+ hunter 2 .*monster -1', log)
    for name in ['Slain', 'Results', 'Report', 'TownReturn']:
        assert (BASE / 'Repeat' / (name + '.png')).stat().st_size > 10000
    return dict(quest=303, room=1, outbound_samples=len(run), combat_samples=len(fight),
                initial_hp=1720, final_hp=0, returned_to_village=True,
                evidence='Repeat/Report.png')


def paired_trial():
    folder = BASE / 'Local hunt'
    logs = []
    for name in ['HunterA', 'HunterB']:
        log = (folder / (name + '.txt')).read_text()
        assert 'quest 10106, 2 hunter(s): monster 0' in log
        assert 'hub server list requests out: 0' in log and '[exit] code 0' in log
        assert 'context: hunt' in log and '[terrain] opened 405 field textures' in log
        commands = (folder / (name + ' controls.txt')).read_text().splitlines()
        assert all(re.fullmatch(r'(?:[ABXRY]|ZL|DOWN|UP|LEFT|RIGHT|STICK_[A-Z]+|shot|fps|frame|peek|sdlquit)(?: [^\n]+)?', cmd)
                   for cmd in commands if cmd.strip())
        logs.append(log)
    assert 'hosting, 1 player(s) joined' in logs[0] and 'state: connected' in logs[1]
    climb = samples(folder / 'HighTrail.csv')
    combat = samples(folder / 'fight.csv')
    assert all(r['runs'] == '1' for r in climb)
    areas = [int(n) for n in re.findall(r'\[field\] \d+ hunter (\d+)', logs[0])]
    assert [k for k, _ in groupby(areas)] == [0, 1, 2, 4, 5]
    steps = {}
    for row in map(json.loads, (folder / 'positions.jsonl').read_text().splitlines()):
        assert row['slot'] == row['client'] and row['owner'] == 0
        assert row['runs'] == 1 - row['client'] and row['room'] == 1
        assert all(p[3] == 1 and p[4] > 0 for p in row['players'])
        steps.setdefault(row['step'], []).append(row)
    assert all([r['client'] for r in pair] == [0, 1] for pair in steps.values())
    for name in ['Camp', 'Split']:
        assert steps[name][0]['players'] == steps[name][1]['players']
    assert math.dist(*[p[:3] for p in steps['Split'][0]['players']]) > 15000
    before, after = ([r['health'] for r in steps[s]] for s in ['Approach', 'After attacks'])
    assert before == [1340, 1340] and after == [1230, 1230]
    hits = [list(map(int, re.findall(r'\[damage\] (?:melee|peer) (\d+)', log))) for log in logs]
    assert sum(hits[0]) == before[0] - after[0] and sum(hits[1]) == 115
    return dict(quest=10106, room=1, client_samples=2*len(steps), high_trail_samples=len(climb),
                combat_samples=len(combat), hunter_areas=[0, 1, 2, 4, 5], hp_before=before,
                hp_after=after, original_hud_totals=[sum(h) for h in hits], quest_completed=False)



def confirmed_hits():
    """Compare HUD messages in order, including repeated identical damage values."""
    folder = BASE / 'Hit check'
    events = []
    for i, name in enumerate(('HunterA', 'HunterB')):
        log = (folder / (name + '.txt')).read_text()
        assert 'quest 10106, 2 hunter(s): monster 0' in log and '[exit] code 0' in log
        assert 'hub server list requests out: 0' in log
        commands = (folder / (name + ' controls.txt')).read_text().splitlines()
        assert len([c for c in commands if c.startswith('poke ')]) == 3
        packets = [(direction, int(seq), int(amount)) for direction, seq, amount in
                   re.findall(r'\[field-hit\] (sent|received) (\d+) amount (\d+)', log)]
        assert packets and all(p[0] == ('received' if i else 'sent') for p in packets)
        assert len(set(p[1] for p in packets)) == len(packets)
        events.append(sorted((seq, amount) for _, seq, amount in packets))
        numbers = [int(value) for value in re.findall(r'\[damage\] \w+ (\d+)', log)]
        assert numbers == [p[2] for p in packets]
    assert events[0] == events[1]
    readings = [json.loads(s) for s in (folder / 'positions.jsonl').read_text().splitlines()]
    assert all(r['room'] == 1 and r['owner'] == 0 and r['client'] == r['slot'] for r in readings)
    health = {step: [r['health'] for r in readings if r['step'] == step] for step in ('Before', 'Burst', 'Quiet', 'Final')}
    assert health['Before'] == [1460, 1460] and health['Final'] == [1417, 1417]
    assert len(events[0]) == 20 and sum(v for _, v in events[0]) == 42
    return dict(health=health, unattributed_health_loss=1, quest=10106, matching_hits=len(events[0]), damage=sum(v for _, v in events[0]),
                test_placement=True, quest_completed=False)


if __name__ == '__main__':
    result = dict(installed=release(), trials=audit(), solo_clear=solo_clear(), local=paired_trial(), confirmed=confirmed_hits())
    (BASE / 'Live checks.json').write_text(json.dumps(result, indent=2) + '\n')
    print(result['trials'])
