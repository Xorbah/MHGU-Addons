"""Reconcile the isolated hunt recorder with independent HUD events."""
import json
import math
from pathlib import Path
import re
import sys


def check(path):
    run = json.loads(path.read_text())
    rows = run['rows']
    log = path.with_suffix('.log').read_text(errors='replace')
    assert 'GreatbowFeedback: loaded' in log and '[greatbow-hud] HUD pipeline 0' in log
    assert 'loaded subsdk3 at 02fd5000' in log and run['gear'][0] == 26
    assert '[dummy] summoned' not in log and '[dummy] holding' not in log
    events = re.findall(r'\[greatbow-hud\] (\w+) (\w+) phase=(\d+) tick=(\d+)', log)
    assert events
    for name, shield, phase, tick in events:
        phase, tick = int(phase), int(tick)
        if phase == 3:
            assert name == ('STRAIN' if tick >= 60 else 'OVERDRAW' if tick >= 24 else 'FULL')
        elif phase == 2:
            assert name in ('DRAW', 'QUEUED', 'EARLY')
            if name == 'EARLY':
                # Fast and landing timelines unlock at still later markers.
                assert tick >= 39
        else:
            assert name == {1:'PLANT', 4:'FIRED'}[phase]
    active = [x for x in rows if x[2] in (1,2,3) and x[1] == [16,2]]
    plants = {}
    for row in active:
        plants.setdefault(row[4][0], []).append(row)
    assert plants
    peak = max(math.dist(x[23][::2], x[17][::2]) for x in active)
    rotations = max(len({x[11] for x in group}) for group in plants.values())
    anchors = max(len({tuple(x[17]) for x in group}) for group in plants.values())
    braces = rows[-1][14][6]
    perfect = rows[-1][19][0]
    strikes = re.findall(r'perfect strike audio=(\d) enabled=(\d)',log)
    assert len(strikes) == perfect and all(a == b for a,b in strikes)
    assert all(max(x[14][6] for x in group)-min(x[14][6] for x in group)<=1 for group in plants.values())
    # The recorder reads the action before HP and yaw. A damaging knockback can
    # change yaw on the boundary sample. Report it and verify the next reaction.
    hit_turns = []
    for i, (old, new) in enumerate(zip(rows,rows[1:])):
        if (old[1] == new[1] == [16,2] and old[2] in (1,2,3) and new[2] in (1,2,3)
                and old[4][0] == new[4][0] and old[11] != new[11]):
            assert new[5] < old[5] and rows[i+2][1][0] >= 64
            hit_turns.append(dict(draw=new[4][0],hp_lost=old[5]-new[5],reaction=rows[i+2][1]))
    assert peak < .01 and anchors == 1
    for group in plants.values():
        if len({x[11] for x in group}) != 1:
            assert group[0][4][0] in {h['draw'] for h in hit_turns}
    commands = re.findall(r'\[control\] (\w+) (\d+) at frame (\d+)',log)
    requests = [(int(frame),int(duration)) for button, duration, frame in commands if button == 'R']
    starts = {int(frame) for frame in re.findall(r'\[moves\] (\d+) pl \w+ do 0010:002 ',log)}
    actions = [(int(n),action) for n,action in re.findall(r'\[moves\] (\d+) pl \w+ is (\w+:\d+)',log)]
    results = []
    for frame,duration in requests:
        previous = next((action for n,action in reversed(actions) if n < frame),None)
        delay = next((n for n in range(duration) if frame+n in starts),None)
        results.append(dict(frame=frame,previous_action=previous,held=duration,frames_until_request=delay))
    return dict(tag=run['tag'], stop=run['end'], controller_commands=len(commands),
                draw_inputs=results,
                draws=len(plants), releases=rows[-1][4][1], planted_samples=len(active),
                max_horizontal_drift=peak, max_headings_per_plant=rotations, hit_turns=hit_turns,
                brace_activations=braces, perfect_braces=perfect, chimes_accepted=sum(int(a) for a,b in strikes),
                charge_states=sorted({e[0] for e in events}), shield_states=sorted({e[1] for e in events}),
                hold_ticks=[max((x[3] for x in a if x[2]==3),default=None) for a in plants.values()])


if __name__ == '__main__':
    print(json.dumps([check(Path(arg)) for arg in sys.argv[1:]],indent=2))
