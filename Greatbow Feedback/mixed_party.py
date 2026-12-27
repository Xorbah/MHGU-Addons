"""Controller-only mixed hunt. Run beside pair_recorder.py in a four-client trial."""
import json
import math
import time
from pair_recorder import Peer, party_size, study
from local_pair import guest_greatbow

STICKS = ('UP', 'UPLEFT', 'LEFT', 'DOWNLEFT', 'DOWN', 'DOWNRIGHT', 'RIGHT', 'UPRIGHT')
WEAPONS = (17, 26, 11, 7) if guest_greatbow else (26, 17, 11, 7)


def commands(view, weapon, target, count):
    player = view['players'].get(view['slot'])
    if not player or not player['hp'] or player['gear'][0] & 31 != weapon:
        return
    monster = next((m for m in view['enemies'].values()
                    if m['id'] == target and m['hp'] and m['area'] == player['area']), None)
    if not monster or player['act'][0] not in (1, 2, 3, 16):
        return
    if weapon == 26 and (not player['bound'] or player['phase']):
        return
    x, _, z = player['pos']
    mx, _, mz = monster['pos']
    (cx, _, cz), (ax, _, az) = view['camera']
    yaw = math.atan2(mx-x, mz-z) - math.atan2(ax-cx, az-cz)
    stick = 'STICK_' + STICKS[round(yaw*4/math.pi) % 8]
    dist = math.hypot(mx-x, mz-z)
    if dist > {26: 900, 17: 710, 11: 800, 7: 240}[weapon]:
        return [stick+' 26'], .75, False
    if weapon == 7:
        return [stick+' 10', 'X 11 7', 'A 8 62'], 2.3, True
    if not player['drawn']:
        return ['X 9'], 1.6, False
    if weapon == 11:
        return [stick+' 10', ('X' if count % 7 == 0 else 'A')+' 8 8'], 1.35, True
    if weapon == 17:
        return [stick+' 14', 'R 74 12'], 3.2, True
    # Poll for the end of recovery instead of waiting out a wall-clock cycle.
    # The phase check above leaves the native draw, release and recovery intact.
    return [stick+' 12', 'R 54 10'], 1.6 if guest_greatbow else 5.2, True


def run(seconds=240, target=85):
    if party_size != 4 or not (study/'pair.jsonl').exists():
        raise RuntimeError('Start the four-client recorder first')
    party = [Peer(i) for i in range(1, 5)]
    due, count = [0]*4, [0]*4
    end = time.monotonic()+seconds
    with (study/'mixed.jsonl').open('a') as log:
        while time.monotonic() < end and not (study/'stop-mixed').exists():
            for i, peer in enumerate(party):
                if not peer.alive():
                    return
                now = time.monotonic()
                if now < due[i]:
                    continue
                state = peer.sample()
                result = commands(state, WEAPONS[i], target, count[i])
                if result:
                    buttons, delay, action = result
                    peer.send(*buttons)
                    count[i] += action
                    due[i] = now+delay
                    print(json.dumps([now, i+1, state['slot'], buttons]), file=log, flush=True)
            time.sleep(.15)


if __name__ == '__main__':
    run()
