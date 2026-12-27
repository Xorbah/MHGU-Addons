"""Offline regression for the Reef 8257 loss. Does not install or run a game."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
REEF = HERE.parents[1] / 'Review/Expedition/Settle/Reef'
from field_paths import WORK


def _time(stamp):
    h, m, s = stamp.strip('[]').split(':')
    return int(h)*3600 + int(m)*60 + float(s)


def _run(exe, events):
    data = ''.join(f'{t:.6f} {kind} {n}\n' for t, kind, n in events)
    run = subprocess.run([str(exe)], input=data, text=True, capture_output=True, check=True)
    rows = [(float(t), int(a), int(b)) for t, a, b in
            (line.split() for line in run.stdout.splitlines())]
    return dict(samples=len(events), original_neutral=sum(a for t,a,b in rows),
                candidate_neutral=sum(b for t,a,b in rows),
                changed=[[t,a,b] for t,a,b in rows if a != b])


def replay(folder=REEF):
    path = Path(folder)
    if path.is_dir():
        path /= 'HunterA.txt'
    events, markers, draws, sent = [], {}, [], []
    with path.open(encoding='utf-8-sig', errors='replace') as stream:
        for line in stream:
            if '[field-track] sent ' in line:
                w = line.split()
                event = (_time(w[0]), 'S', int(w[5]))
                markers[int(w[3])] = event
                events.append(event)
            elif '[field-hit] sent ' in line or '[field-loss] sent ' in line:
                w = line.split()
                sent.append((int(w[3]), _time(w[0]), w[1], int(w[5])))
                if w[1] == '[field-hit]':
                    events.append((_time(w[0]), 'H', int(w[5])))
            elif '[glide] ' in line and 8255 <= len(markers) <= 8260:
                w = line.split()
                draws.append((int(w[2]), float(w[3]), int(w[4]), int(w[5]),
                              float(w[6]), int(w[7])))
    # Require the recorded incident, not just a conveniently sized shortfall.
    window = [markers[i] for i in range(8256,8261)]
    assert [e[2] for e in window] == [756,749,749,749,749]
    assert round(1000*(window[2][0]-window[1][0])) == 1598
    assert not any(window[0][0] <= t <= window[-1][0] for _,t,_,_ in sent)
    draws = [d for d in draws if 34403 <= d[0] <= 34408]
    assert [d[0] for d in draws] == list(range(34403,34409))
    assert [d[3] for d in draws] == list(range(25888,25894))
    assert len({d[2] for d in draws}) == 1 and draws[0][2] != 0
    assert [d[5] for d in draws] == [756,749,749,749,749,749]
    assert [s for s,_,_,_ in sent] == list(range(1,len(sent)+1))
    hits = sum(n for _,_,tag,n in sent if tag == '[field-hit]')
    neutral = sum(n for _,_,tag,n in sent if tag == '[field-loss]')
    assert markers[1][2] == 1340 and markers[12540][2] == 0
    assert (len(sent),hits,neutral) == (544,933,400)
    env = os.environ.copy()
    for key in ('global','local'):
        env.setdefault(f'ZIG_{key.upper()}_CACHE_DIR', str(WORK/f'zig-{key}-cache'))
    with tempfile.TemporaryDirectory() as temp:
        exe = Path(temp)/'settled_loss.exe'
        zig = WORK/'windows-tools/ziglang/zig.exe'
        subprocess.run([str(zig),'cc','-std=c11','-O0','-UNDEBUG','-Wall','-Wextra',
                        '-Werror',str(HERE/'test_settled_loss.c'),'-o',str(exe)],
                       cwd=temp, env=env, check=True)
        marker = _run(exe, window)
        draw = _run(exe, [(d[1],'S',d[5]) for d in draws])
        publication = _run(exe, [(d[4],'S',d[5]) for d in draws])
        whole = _run(exe, events)
    assert marker['changed'] == whole['changed'] == [[markers[8259][0],0,7]]
    assert whole['original_neutral'] == neutral and whole['candidate_neutral'] + hits == 1340
    assert draw['changed'] == [[draws[4][1],0,7]]
    assert publication['changed'] == [[draws[5][4],0,7]]
    assert all(r['original_neutral']==0 and r['candidate_neutral']==7
               for r in (marker,draw,publication))
    return dict(scope='Offline C ledger replay. Marker, publication and draw clocks are '
                      'proxies for internal loss observations. The harness assumes a single '
                      'unchanged owner and target. No packet delivery or live fix is implied.',
                recorded=dict(start_hp=1340,end_hp=0,numbered=len(sent),confirmed=hits,
                              neutral=neutral,unexplained=1340-hits-neutral),
                intervals_ms=dict(marker=1598,draw=round(1000*(draws[3][1]-draws[2][1]),3),
                                  publication=round(1000*(draws[4][4]-draws[3][4]),3)),
                marker_window=marker,draw_window=draw,publication_window=publication,
                whole_marker_stream=whole,guards_passed=True)


if __name__ == '__main__':
    print(json.dumps(replay(*sys.argv[1:]),indent=2))
