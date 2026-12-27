"""Review a recorded mixed hunt with a Greatbow guest and unequal frame caps."""
from collections import Counter
import json
from pathlib import Path
import re
import sys

from review_mixed import mixed


def tempo(root):
    result = mixed(root)
    guest, = (i for i,p in result['party'].items() if p['gear'][0] & 31 == 26)
    if result['party'][guest]['slot'] == 0:
        raise ValueError('Expected the Greatbow on a guest')
    slot = result['party'][guest]['slot']
    attempts, releases = [], []
    last_phase = last_count = 0
    release_at = recovered = None
    with (root/'pair.jsonl').open() as stream:
        for line in stream:
            if not line.endswith('\n'):
                break
            row = json.loads(line)
            t, view = row[0], row[guest]
            actor = view['players'].get(str(slot))
            if not actor or not actor['bound'] or actor['gear'][0] & 31 != 26:
                continue
            phase, count = actor['phase'], actor['shots']
            if count > last_count:
                # Keep the full denominator even after a cart. Record who was
                # still in range to see an effect at the time of release.
                present = [i for i,peer in enumerate(row[1:],1)
                           if (local := peer['players'].get(str(peer['slot'])))
                           and local['area'] == actor['area'] and local['hp'] > 0]
                releases.append(dict(shot=count, at=t, area=actor['area'],
                                     action=actor['act'], alive_in_area=present))
                release_at, recovered = t, None
            if release_at is not None and recovered is None and phase == 0:
                recovered = t
            if phase in (1,2) and last_phase not in (1,2,3) and release_at is not None:
                attempts.append(dict(after=last_count, at=t,
                                     seconds_after_launch=round(t-release_at,3),
                                     seconds_after_recovery=round(t-recovered,3) if recovered else None))
                release_at = None
            last_phase, last_count = phase, count
    rates, catchups, aligned, retries = {}, [], [], []
    counts = Counter()
    for i in result['party']:
        log = (root/f'p{i}'/'log.txt').read_text(errors='replace')
        caps = re.findall(r'\[control\] frame rate target (\d+)', log)
        # Use native frame counters and monotonic event times. Caps are not
        # measured rates, and the samples do not count displayed GPU frames.
        stamps = [(int(n),float(t)) for n,t in re.findall(
            r'\[moves\] (\d+) pl \w+ is [0-9a-f]+:\d+ \(([0-9.]+) s\)', log)]
        frames = elapsed = 0
        for start,end,_ in result['shared_windows']:
            part = [(n,t) for n,t in stamps if start <= t <= end]
            if len(part)>1 and part[-1][0]>part[0][0]:
                frames += part[-1][0]-part[0][0]
                elapsed += part[-1][1]-part[0][1]
        rates[i] = dict(caps=[int(v) for v in caps], frame_span=frames,
                        seconds=round(elapsed,3), frames_per_second=round(frames/elapsed,2) if elapsed else None)
        for n,tick in re.findall(r'\[gb-link\] catchup slot=%d shot=(\d+) tick=(\d+)' % slot, log):
            catchups.append(dict(peer=i, shot=int(n), tick=int(tick)))
        for n in re.findall(r'\[gb-link\] aligned slot=%d shot=(\d+)' % slot, log):
            aligned.append(dict(peer=i, shot=int(n)))
        for n,phase in re.findall(r'\[gb-link\] landing retry slot=%d after=(\d+) phase=(\d+)' % slot, log):
            retries.append(dict(peer=i, after_native=int(n), phase=int(phase)))
        # The general reviewer keeps only the last binding per shell.
        for n in re.findall(r'\[gb-link\] bound slot=%d shot=(\d+) ' % slot, log):
            counts[i,int(n)] += 1
    plants = {int(n):int(key) for n,key in re.findall(
        r'\[gb-link\] plant slot=%d shot=(\d+) key=(\d+)' % slot,
        (root/f'p{guest}'/'log.txt').read_text(errors='replace'))}
    bindings = [a for a in result['bindings'] if a['slot']==slot]
    received = {(a['peer'],a['shot']) for a in bindings if a['plant']==plants.get(a['shot'])}
    # A sampling gap must not shrink the number of copies expected.
    numbers = set(plants) | {r['shot'] for r in releases}
    expected = {(i,n) for i in result['party'] if i!=guest for n in numbers}
    result['playback'] = dict(guest=guest, slot=slot, releases=releases, replants=attempts,
        frame_rates=rates, catchups=catchups, adjusted_origins=aligned, landing_retries=retries,
        expected=len(expected), matched=len(received & expected),
        missing=sorted(expected-received), unexpected=sorted(set(counts)-expected),
        duplicates=sorted(key for key,n in counts.items() if n>1),
        unsampled=sorted(set(plants)-{r['shot'] for r in releases}))
    return result


if __name__ == '__main__':
    print(json.dumps(tempo(Path(sys.argv[1])), indent=2))
