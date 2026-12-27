"""Replay a short loss of tracking from an existing local quest, without a client."""
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import tempfile

from drift_metrics import _delta, _ms
from glide_draws import read_draws

HERE = Path(__file__).resolve().parent
CAPTURE = HERE.parents[1] / 'Review/Expedition/Glide/Late'
from field_paths import WORK


def _inputs(folder):
    host, guest = folder / 'HunterA.txt', folder / 'HunterB.txt'
    owner = {d.serial: d for d in read_draws(host) if 9740 <= d.serial <= 9765}
    assert sorted(owner) == list(range(9740, 9766))
    assert len({d.epoch for d in owner.values()}) == 1 and owner[9742].epoch
    assert len({d.actor for d in owner.values()}) == 1
    # In this capture the host monster is 0x0c181480. +0x73e0 carries
    # its action, sampled less frequently than the chart or collision.
    actions = {}
    for line in host.read_text(errors='replace').splitlines():
        if '[peek] 0c188860:' not in line:
            continue
        at = _ms(line)
        if -350 <= _delta(at, _ms(owner[9742].stamp)) <= 1150:
            actions[at] = int(line.split()[3], 16) & 65535
    assert len(actions) >= 3 and set(actions.values()) == {0x0607}
    draws = [d for d in read_draws(guest)
             if owner[9740].published - .12 <= d.now <= owner[9765].published + .15]
    rows = []
    for line in guest.read_text(errors='replace').splitlines():
        if '[replica-check] ' not in line:
            continue
        w = line.split()
        serial = int(w[2])
        if serial not in owner:
            continue
        d = owner[serial]
        age, gap = float(w[4]), float(w[6])
        hp, owner_hp = int(w[16]), int(w[18])
        assert hp == owner_hp == d.hp and w[10] == '1'
        assert bool(int(w[12])) == (serial <= 9742)
        now = d.published + age
        # During the discontinuity a preceding draw can still show the
        # old guest pose. Pick the closest *distance* within a short window.
        # Rescale the direction to the gap actually logged at collision.
        near = [a for a in draws if abs(a.now-now) <= .08 and a.hp == hp]
        arrow = min(near, key=lambda a: (abs(math.dist(a.actor,d.actor)-gap), abs(a.now-now)))
        length = math.dist(arrow.actor, d.actor)
        assert length > 0
        guest_pos = [x+(v-x)*gap/length for x,v in zip(d.actor, arrow.actor)]
        rows.append(dict(serial=serial, timestamp=w[0], published=d.published, age=age,
                         gap=gap, hp=hp, owner=d.actor, guest=guest_pos,
                         direction_frame=arrow.frame, action=next(iter(actions.values()))))
    assert [r['serial'] for r in rows[:4]] == [9740,9741,9742,9743]
    assert rows[-1]['serial'] == 9765
    assert [a['serial'] for a,b in zip(rows,rows[1:]) if a['serial']==b['serial']] == [9744,9748]
    return rows, len(actions)


def replay(folder=CAPTURE):
    rows, action_reads = _inputs(Path(folder))
    data = ''.join(' '.join(map(str, (r['serial'],r['published'],r['age'],r['hp'],
                                      r['action'],r['gap'],*r['owner'],*r['guest'])))+'\n'
                   for r in rows)
    env = os.environ.copy()
    env.setdefault('ZIG_GLOBAL_CACHE_DIR', str(WORK / 'zig-global-cache'))
    env.setdefault('ZIG_LOCAL_CACHE_DIR', str(WORK / 'zig-local-cache'))
    with tempfile.TemporaryDirectory(dir=WORK / 'connected-field-0222') as tmp:
        exe = Path(tmp) / 'ground_hold.exe'
        subprocess.run([str(WORK / 'windows-tools/ziglang/zig.exe'), 'cc', '-std=c11',
                        '-O0', '-UNDEBUG', '-Wall', '-Wextra', '-Werror',
                        str(HERE / 'test_ground_hold.c'), '-o', str(exe)],
                       check=True, env=env, cwd=tmp)
        results = subprocess.run([str(exe)], input=data, text=True, stdout=subprocess.PIPE,
                                 check=True, cwd=tmp).stdout.splitlines()
    assert len(results) == len(rows)
    for r,line in zip(rows,results):
        serial, old, held, count, new, distance, elapsed = line.split()
        assert int(serial) == r['serial']
        r.update(baseline=bool(int(old)), held=bool(int(held)), bridge=int(count),
                 accepted=bool(int(new)), step=float(distance), bridge_ms=float(elapsed))
    episode = rows[3:]
    held = [r for r in episode if r['held']]
    moved = [r for r in episode if r['accepted']]
    assert held and moved and not any(r['baseline'] for r in episode)
    assert all(r['held'] and r['step'] == 0 for r in episode if r['gap'] >= 3600)
    assert moved[0]['serial'] == 9757 and moved[0]['bridge'] == 6
    hashes = {file: hashlib.sha256((HERE/file).read_bytes()).hexdigest()
              for file in ('replica.h','ground_hold.h','test_ground_hold.c')}
    return dict(scope='Paired policy replay of the Late capture. Host publication times and '
                      'stationary actor XYZ are from the host chart trace. Guest gap, sample age, '
                      'HP and corroboration are from collision checks. Guest direction is estimated '
                      'from nearby chart reads. Each tick starts from its measured gap, with no '
                      'accumulated simulated movement. Three close readings initialize the match. '
                      'The replay uses one synthetic species ID and assumes action 0x0607 between '
                      'native action reads. It tests authorization, not a live recovery or landing.',
                hashes=hashes, action_reads=action_reads, peak_gap=max(r['gap'] for r in episode),
                held_checks=len(held), held_publications=len({r['serial'] for r in held}),
                baseline_accepted=sum(r['baseline'] for r in episode), resumed_checks=len(moved),
                first_recovery_serial=moved[0]['serial'], first_recovery_ms=moved[0]['bridge_ms'],
                maximum_step=max(r['step'] for r in episode), rows=rows)


if __name__ == '__main__':
    print(json.dumps(replay(), indent=2, allow_nan=False))
