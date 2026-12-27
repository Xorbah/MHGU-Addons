"""Cross-check shot numbers against observed plants in a pair_recorder trial.

Use the most recent sampled planted heading. Samples without a witnessed draw
are inconclusive. This is for diagnosis of past hunts, not game input.
"""
import json
import math
from pathlib import Path
import sys


def nearest(v):
    return int(math.copysign(math.floor(abs(v) + 0.5), v))


def audit(root):
    last = {}
    draws = {}
    shots = {}
    owners = {}
    for name in ('pair.jsonl', 'remaining.jsonl'):
        path = root/name
        if not path.exists():
            continue
        with path.open() as stream:
            for line in stream:
                if not line.endswith('\n'):
                    continue
                _, *peers = json.loads(line)
                for i, peer in enumerate(peers, 1):
                    for label, actor in peer['players'].items():
                        if not actor['bound'] or actor['gear'][0] != 26:
                            continue
                        slot = int(label)
                        if slot == peer['slot']:
                            owners.setdefault(slot, i)
                        k = i, slot
                        n = actor['shots']
                        if n > last.get(k, 0):
                            plant = draws.pop(k, None)
                            if plant and plant[0] == n-1:
                                shots.setdefault(k, {})[n] = plant[1]
                        last[k] = n
                        if actor['phase'] in (1, 2, 3) and actor['act'] == [16, 2]:
                            x, _, z = actor['anchor']
                            draws[k] = n, [actor['area'], nearest(x*4), nearest(z*4), actor['yaw']]
    result = []
    for (peer, slot), observed in sorted(shots.items()):
        owner = owners.get(slot)
        if peer == owner:
            continue
        original = shots.get((owner, slot), {})
        for n, key in observed.items():
            if key != original.get(n):
                result.append(dict(observer=peer, slot=slot, native=n, observed=key,
                                   expected=original.get(n),
                                   candidates=[j for j, v in original.items() if v == key]))
    return result


if __name__ == '__main__':
    print(json.dumps(audit(Path(sys.argv[1])), indent=2))
