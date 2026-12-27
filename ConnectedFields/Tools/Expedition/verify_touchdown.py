"""Reproduce Gale's first 5->2 drop and its unmodified landing confirmation."""
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import tempfile

from drift_metrics import _delta, _ms
from field import ROOT
from glide_draws import nearest, read_draws
from hop_reads import _batches, _xyz

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[1]/'Review/Expedition/Glide'


def _fixture(folder):
    host, guest = [read_draws(folder/(seat+'.txt')) for seat in ('HunterA','HunterB')]
    path = [h for h in host if 8718 <= h.serial <= 8783]
    assert [h.serial for h in path] == list(range(8718,8784))
    assert len({h.epoch for h in path}) == 1 and all(h.hp == 1398 for h in path)
    by_serial = {h.serial:h for h in path}
    drop = by_serial[8781]
    assert drop.frame == 20251 and drop.actor == (12987.70,-59.27,-3618.32)
    assert by_serial[8780].actor[1]-drop.actor[1] > 9700
    # The control frame independently sampled the host actor, action and HP.
    # Its request did not include the second position in the status block.
    _, _, reads = next(r for r in _batches(folder/'HunterA.txt') if r[0] == 20252
                       and 0x0c1c0830 in r[2] and 0x0c1c7bd0 in r[2])
    control = _xyz(reads[0x0c1c0830][1])
    assert math.dist(control, drop.actor) < .01
    assert reads[0x0c1c7bd0][1][0] & 65535 == 0x6402
    assert reads[0x0c1c1fa0][1][0] == drop.hp
    callbacks = {h.serial:[] for h in path}
    with (folder/'HunterB.txt').open(errors='replace') as fp:
        for line in fp:
            if '[glide-flight]' not in line:
                continue
            w = line.split()
            key = int(w[2])
            if key in callbacks:
                callbacks[key].append((float(w[4]), *map(int,w[6::2])))
    shown = next(g for g in guest if g.frame == 22395)
    assert shown.hp == drop.hp and shown.epoch == drop.epoch and shown.seq == 2772
    assert shown.actor == (13104.32,9726.24,-3671.72)
    assert math.dist(shown.packet, by_serial[8779].actor) < .01
    assert callbacks[8781] == [(.0009,1,1,0,0)]
    assert len(callbacks[8782]) == 2 and callbacks[8783][0][-1] == 2
    # The packet receipt clock is not available in this build. Use the first
    # draw showing marker 2772, an upper bound on its actual receipt time.
    marker = next(g for g in guest if g.seq == shown.seq)
    age = drop.published+callbacks[8781][0][0]-marker.now
    assert 0 < age < .165
    data = [f'{age:.9f} ' + ' '.join(map(str, shown.packet))]
    times = [g.now for g in guest]
    for h in path:
        checks = callbacks[h.serial]
        data.append(' '.join(map(str, [h.serial,h.hp,h.epoch,h.published,*h.actor,len(checks)])))
        for check in checks:
            g = shown if h.serial == 8781 else guest[nearest(times, h.published+check[0])]
            assert g.hp == h.hp and abs(g.now-h.published-check[0]) <= .1
            data.append(' '.join(map(str, [*check,*g.actor])))
    evidence = dict(host_frame=drop.frame, guest_frame=shown.frame, host=list(drop.actor),
        guest=list(shown.actor), control_frame=20252, control_position=list(control),
        observed_vertical_gap=round(shown.actor[1]-drop.actor[1], 3),
        draw_skew_ms=round((shown.now-drop.now)*1000, 3),
        prior=[dict(serial=k, pos=list(by_serial[k].actor), published=by_serial[k].published)
               for k in (8779,8780)], marker=shown.seq, publication=drop.published,
        publication_age_ms=callbacks[8781][0][0]*1000, marker_display_age_ms=round(age*1000, 3),
        distinct_publications=len(path), callbacks=sum(map(len, callbacks.values())))
    return '\n'.join(data)+'\n', evidence


def replay():
    """Return a JSON-compatible unit and recorded-event replay report."""
    if not __debug__:
        raise RuntimeError('Touchdown replay requires Python assertions')
    folder = BASE/('Gale' if (BASE/'Gale/HunterA.txt').is_file() else 'Live')
    data, evidence = _fixture(folder)
    zig = ROOT.parent/'windows-tools/ziglang/zig.exe'
    env = os.environ.copy()
    env.setdefault('ZIG_GLOBAL_CACHE_DIR', str(ROOT.parent/'zig-global-cache'))
    env.setdefault('ZIG_LOCAL_CACHE_DIR', str(ROOT.parent/'zig-local-cache'))
    with tempfile.TemporaryDirectory(dir=ROOT) as temp:
        exe = Path(temp)/'touchdown.exe'
        subprocess.run([str(zig), 'cc', '-std=c11', '-O0', '-UNDEBUG', '-Wall', '-Wextra',
                        '-Werror', str(HERE/'test_touchdown.c'), '-o', str(exe)],
                       cwd=ROOT, env=env, check=True)
        output = subprocess.run([str(exe)], input=data, text=True, check=True,
                                stdout=subprocess.PIPE).stdout.splitlines()
    rejected = [line.split()[1] for line in output if line.startswith('reject ')]
    steps = []
    for line in output:
        if not line.startswith('step '):
            continue
        _, serial, repeat, move, contact, stable, when = line.split()
        steps.append(dict(serial=int(serial), callback_index=int(repeat), move=int(move),
                          contact=bool(int(contact)), stable=int(stable), now=float(when)))
    assert len(set(rejected)) == len(rejected) >= 16
    assert [s['serial'] for s in steps] == [8779,8780,8781,8782,8782,8783]
    assert [s['serial'] for s in steps if s['contact']] == [8781]
    assert [s['move'] for s in steps] == [1,1,0,0,0,2]
    assert [s['stable'] for s in steps] == [0,0,1,2,2,0]
    elapsed = round((steps[-1]['now']-steps[2]['now'])*1000, 3)
    assert elapsed >= 65
    def sha(name):
        return hashlib.sha256((HERE/name).read_bytes()).hexdigest()
    return dict(scope='Offline replay with recorded host XYZ, publication times, HP and guest callback '
        'ages. The spike uses guest draw 22395. Other guest poses use the nearest draw. The trace provides '
        'the prior flight match and the party marker. First display approximates marker receipt. Identity '
        'uses nonzero substitute IDs. The controller corroborates the owner actor, not its second status '
        'transform. Actor/status agreement is modeled true and tested false separately. No live write or '
        'change in rendered position is inferred from these decisions.',
        capture=folder.name, policy=sha('touchdown.h'), test=sha('test_touchdown.c'),
        evidence=evidence, contacts=1, first_contact=8781, landing=8783, landing_confirmation_ms=elapsed,
        stable_updates=3, steps=steps, negative_tests=rejected)


if __name__ == '__main__':
    print(json.dumps(replay(), indent=2, allow_nan=False))
