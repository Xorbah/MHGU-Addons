"""Coordinate controller inputs for the four isolated Greatbow test clients.

Start after all four hunters reach the monster. This never writes game memory.
The recorder measures the actual shots separately from these input attempts.
"""
import json
import math
import time

from pair_recorder import Peer, party_size, study


def volley(party, target=85):
    sticks = ('UP', 'UPLEFT', 'LEFT', 'DOWNLEFT', 'DOWN',
              'DOWNRIGHT', 'RIGHT', 'UPRIGHT')
    attempts = []
    for peer in party:
        view = peer.sample()
        slot = view['slot']
        actor = view['players'].get(slot)
        if not actor or not actor['hp'] or not actor['bound'] or actor['gear'][0] != 26:
            continue
        monster = next((e for e in view['enemies'].values() if e['id'] == target
                        and e['hp'] and e['area'] == actor['area']), None)
        if not monster or actor['phase'] or actor['act'][0] not in (1, 2, 16):
            continue
        x, _, z = actor['pos']
        mx, _, mz = monster['pos']
        (cx, _, cz), (ax, _, az) = view['camera']
        yaw = math.atan2(mx-x, mz-z) - math.atan2(ax-cx, az-cz)
        stick = sticks[round(yaw*4/math.pi) % 8]
        commands = [] if actor['drawn'] else ['X 10']
        start = 6 if actor['drawn'] else 88
        commands.extend([f'STICK_{stick} 12 {start}', f'R 54 {start+10}'])
        attempts.append((peer, slot, commands))
    for peer, _, commands in attempts:
        peer.send(*commands)
    return [slot for _, slot, _ in attempts]


def run(rounds=12, interval=11.5, endurance=False):
    if party_size != 4 or not (study/'pair.jsonl').is_file():
        raise RuntimeError('Start the four-client recorder before firing')
    party = [Peer(i) for i in range(1, 5)]
    stop = study/'stop-volleys'
    with (study/'volleys.jsonl').open('a') as log:
        for _ in range(rounds):
            if stop.exists() or not all(p.alive() for p in party):
                return
            now = time.monotonic()
            # The route controller can hold attacks while moving or regrouping.
            # A stagger or an empty area must not terminate an endurance run.
            slots = [] if endurance and (study/'hold-fire').exists() else volley(party)
            print(json.dumps([now, slots]), file=log, flush=True)
            if not slots and not endurance:
                return
            while time.monotonic() < now+interval:
                if stop.exists():
                    return
                time.sleep(.2)


if __name__ == '__main__':
    run()
