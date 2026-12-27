"""Capture independent Great Maccao / Rathian pivot trials on disposable hunters.
Run from Greatbow Feedback with a fresh GREATBOW_PAIR_TRIAL=network-review-... .
Pass 1 or 2 for the quest. Results are raw pose samples, including interruptions.
"""
import json
import math
import os
import sys
import time

if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in ("1", "2") or not os.getenv("GREATBOW_PAIR_TRIAL"):
        raise SystemExit("Set a fresh GREATBOW_PAIR_TRIAL and pass 1 (Great Maccao) or 2 (Rathian).")
    os.environ.update(GREATBOW_PAIR_FPS="60", GREATBOW_PARTY_SIZE="2",
                      GREATBOW_REGISTERED_PARTY="1", GREATBOW_CLEAR_TRIAL="1",
                      GREATBOW_MIXED_PARTY="1", GREATBOW_GUEST_TRIAL="0",
                      GREATBOW_LOCAL_RELAY="0", GREATBOW_HP_RECOVERY="0")

from local_pair import launch, study
from pair_recorder import Peer


def sample(peer):
    state = peer.sample()
    actor = state['players'].get(0)
    if not actor:
        return None
    u, read = peer.u, peer.read
    h = u(u(0x1a85b58) + 28)
    b = peer.base + peer.symbols['hunters']
    joints, ids = read(h + 0x494, '2I')
    weapon = u(u(h + 0x23a0) + 0x494)
    if not (joints and ids and weapon and actor['bound']):
        return None
    # Read the rendered lower limb in world space independently of the saved stake.
    matrix = read(weapon + 16, '16f')
    tip = [matrix[12+i] - 108.38641*matrix[4+i] + 8*matrix[8+i] for i in range(3)]
    boots = [read(joints + 160*k + 64, '3f') for k in read(ids + 16, 'B2xB')]
    actor.update(time=time.monotonic(), enemy=state['enemies'], boots=boots, tip=tip,
                 face=math.degrees(math.atan2(matrix[4], matrix[6])),
                 dt=read(h + 28, 'f')[0], contact=read(b + 76, '3f'),
                 stick=read(h + 0x140c, 'H2xH'))
    if actor.get('shell'):
        actor['vel'] = read(actor['shell'] + 0x1010, '3f')
    return actor


def summarize(log):
    """Measure only completed draws, ending on the first launched frame."""
    start = None
    results = []
    for line in log.read_text(errors='replace').splitlines():
        if '[gb-pose] ' not in line:
            continue
        data = line.split('[gb-pose] ', 1)[1].split()
        phase, tick, number, fired, yaw = map(int, data[:5])
        values = list(map(float, data[5:]))
        left, right, tip, stake = (values[i:i+3] for i in range(0, 12, 3))
        if phase == 2 and (start is None or stake != start[2] or tick < previous_tick):
            start = left, right, stake, yaw
            count = 0
            drift = error = 0.
        previous_tick = tick
        if start is None:
            continue
        count += 1
        drift = max(drift, math.dist(left, start[0]), math.dist(right, start[1]))
        error = max(error, math.dist(tip, start[2]))
        if phase == 4 and fired:
            turn = ((yaw - start[3] + 32768) % 65536 - 32768) * 360 / 65536
            results.append(dict(shot=number, updates=count, turn=turn,
                                max_boot_drift=drift, max_tip_error=error))
            start = None
    return results


def trial(lane):
    folder = study / f'p{lane}'
    proc = launch(lane, pivot_trial=True)
    log = folder / 'log.txt'
    deadline = time.monotonic() + 360
    while not log.exists() or 'context: hunt' not in log.read_text(errors='replace'):
        if proc.poll() is not None or time.monotonic() > deadline:
            raise RuntimeError(f"Quest failed to load. See {log}")
        time.sleep(1)
    peer = Peer(lane)
    try:
        while peer.sample()['players'].get(0, {}).get('area') != 5:
            if not peer.alive() or time.monotonic() > deadline:
                raise RuntimeError("Hunter did not enter area 5")
            time.sleep(.2)
        time.sleep(1)
        peer.send('X 9', 'R 307 115', 'STICK_RIGHT 175 176', 'R 310 525', 'STICK_LEFT 170 588')
        end = time.monotonic() + 42
        with (folder / 'pivot.jsonl').open('x') as out:
            while peer.alive() and time.monotonic() < end:
                row = sample(peer)
                if row:
                    # An asynchronous read can catch the donor pose between GU's
                    # evaluation and attachment. Keep every row and flag stable pairs.
                    time.sleep(.003)
                    other = sample(peer) or {}
                    row['stable'] = all(row.get(k) == other.get(k) for k in
                                        ('boots', 'pos', 'contact', 'tip', 'yaw', 'phase', 'tick'))
                    print(json.dumps(row), file=out)
                time.sleep(.006)
    finally:
        if peer.alive():
            peer.send('sdlquit')
            time.sleep(2.3)
            peer.send('DOWN 7', 'A 8 55')
        proc.wait(timeout=40)
    print(json.dumps(summarize(log), indent=2))


if __name__ == "__main__":
    trial(int(sys.argv[1]))
