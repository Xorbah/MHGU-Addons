"""Replay the separate, southern boundary crossing from the Late capture."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time

import verify_arrivals as arrivals
from glide_draws import read_draws
from glide_flight import _parallel_start, _parallel_end, _boundary_end


def _mutated(exe, samples, replace):
    data = []
    for r in samples:
        point = replace(r)
        row = [r['serial'], r['hp'], r['published'], r['now'],
               *point, *r['guest'], int(r['ground'])]
        data.append(' '.join(map(str, row)))
    output = subprocess.run([str(exe)], input='\n'.join(data)+'\n', text=True,
                            check=True, stdout=subprocess.PIPE).stdout.splitlines()
    parsed = [list(map(int, line.split())) for line in output]
    assert [v[0] for v in parsed] == [r['serial'] for r in samples]
    return [v[1] for v in parsed]


def _captures(exe, folder, label, begin, end):
    capture = arrivals.BASE / folder
    host, guest = [read_draws(capture/(seat+'.txt')) for seat in ('HunterA','HunterB')]
    return arrivals._trial(exe, folder, label, host, guest,
                           arrivals._sources(capture), begin, end)


def replay():
    """Use the ordinary production-policy harness without changing any capture."""
    if not __debug__:
        raise RuntimeError('Parallel route replay requires Python assertions')
    root, here = arrivals.ROOT, arrivals.HERE
    env = os.environ.copy()
    env.setdefault('ZIG_GLOBAL_CACHE_DIR', str(root.parent/'zig-global-cache'))
    env.setdefault('ZIG_LOCAL_CACHE_DIR', str(root.parent/'zig-local-cache'))
    with tempfile.TemporaryDirectory(dir=root) as temp:
        exe = Path(temp)/'parallel.exe'
        subprocess.run([str(root.parent/'windows-tools/ziglang/zig.exe'), 'cc', '-std=c11',
                        '-O0', '-UNDEBUG', '-Wall', '-Wextra', '-Werror',
                        str(here/'test_arrivals.c'), '-o', str(exe)],
                       check=True, cwd=root, env=env)
        parallel = _captures(exe, 'Late', 'parallel', 11331, 11376)
        original = _captures(exe, 'Detour', 'boundary', 9390, 9431)
        rows = parallel['samples']
        assert all(_parallel_start(r['host']) for r in rows if r['serial'] < 11331)
        assert all(_parallel_end(r['host']) for r in rows if r['ground'])
        assert _boundary_end(original['touchdown']['pos'])
        negatives = {}
        for name, source, position in (
                ('original_landing_from_parallel', parallel, original['touchdown']['pos']),
                ('parallel_landing_from_original', original, parallel['touchdown']['pos']),
                ('guest_only_landing', parallel, [6942,-80,243]),
                ('parallel_radius_exceeded', parallel, [7558,-82,312]),
                ('parallel_height_exceeded', parallel, [7558,9,61])):
            trial = source['samples']
            moves = _mutated(exe, trial, lambda r: position if r['ground'] else r['host'])
            assert moves.count(arrivals.AIR) == source['air']
            assert all(m == (arrivals.NONE if r['ground'] else r['decision'])
                       for r,m in zip(trial,moves)), name
            negatives[name] = dict(air=moves.count(arrivals.AIR), landings=0, rewinds=0)
        for name,position in (('launch_radius_exceeded',[15131,-113,-1928]),
                              ('launch_height_exceeded',[15131,-12,-2179])):
            assert not _parallel_start(position)
            moves = _mutated(exe, rows, lambda r: position if r['serial'] < 11331 else r['host'])
            assert all(m == arrivals.NONE for m in moves), name
            negatives[name] = dict(air=0, landings=0, rewinds=0)
        # Windows can briefly retain the mapped image after the last process exits.
        for _ in range(20):
            try:
                exe.unlink(missing_ok=True)
                break
            except PermissionError:
                time.sleep(.1)
    return dict(scope='Offline Late and Detour boundary decisions from native chart-time XYZ. '
                'The recorded launch and drop use action 0x6402. The harness assumes that action '
                'throughout the interval, including six prior and eight later publications, '
                'a matched identity and continuous corroboration. Nearest guest draws within '
                '100 ms can repeat. Each decision uses the recorded guest pose, so this does '
                'not measure live recovery or mesh synchronization.',
                policy=arrivals._sha(here/'arrivals.h'), test=arrivals._sha(here/'test_arrivals.c'),
                migration=arrivals._sha(here/'migration.h'), replica=arrivals._sha(here/'replica.h'),
                negative_tests=list(arrivals.NEGATIVE)+list(negatives),
                route_rejections=negatives, original_confirmed=original['confirmed_serial'],
                flights=[parallel])


if __name__ == '__main__':
    print(json.dumps(replay(), indent=2, allow_nan=False))
