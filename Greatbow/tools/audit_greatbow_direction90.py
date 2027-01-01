"""Separate signed stick travel from outside displacement during Rathian recovery."""
import argparse
from collections import Counter
import json
import re
from math import cos, sin, tau
from pathlib import Path

from audit_greatbow_field90 import inspect
from audit_greatbow_roster import require
from audit_greatbow_strafe90 import IMAGE, native_checks
from greatbow_direction90 import CASES, HANDOFF, POLICY, RECORDER, handoff, instrument


def travel_limit(tick):
    # Integration reads the old tick, then advances it. Tick 4 is the first
    # observation that can contain a step. A partial trace starts with less travel.
    return 16 * max(0, min(tick, 19) - 3)


def movement(frames, side):
    """Frames contain recovery tick, final heading and hunter world position."""
    require(frames and side in (-1, 1), "Missing firing axis")
    start, yaw, (x, _, z) = frames[0]
    theta = yaw * tau / 65536
    travel = []
    for tick, heading, pos in frames:
        require(heading == yaw and start <= tick <= 20, "Unstable firing axis")
        lateral = side * ((pos[0]-x)*cos(theta) - (pos[2]-z)*sin(theta))
        travel.append((lateral, tick))
    least, at = min(travel)
    most, peak = max(travel)
    bound = travel_limit(at) - travel_limit(start)
    # Allow two units for integer world coordinates in older captures.
    # Never credit a large opposite push as a successful strafe.
    if -least >= 40:
        result = "outside_motion" if -least > bound+2 else "opposite"
    elif most >= 40:
        result = "confirmed"
    else:
        result = "short"
    return dict(result=result, heading=yaw, first_tick=start, last_tick=frames[-1][0],
                along=round(abs(most), 2), opposite=round(abs(least), 2),
                extra_travel=most > travel_limit(peak)-travel_limit(start)+2,
                opposite_tick=at, max_at_opposite=bound)


def incident(field):
    path = field/"great_26_3_NewFieldStrafe90CueB0-807-1.json"
    run = inspect(path, 807, 26, "B")
    shot = run["launches"][5]
    require(shot["strafe"]["side"] == "right" and shot["shot"] == 6, "Wrong input")
    frames = []
    for row in json.loads(path.read_text())["rows"]:
        if row[0] < shot["at"]:
            continue
        if row[2] != 4 or row[1] not in ([16, 0], [16, 1]) or row[3] > 20:
            break
        frames.append((row[3], row[22], row[10][:3]))
    result = movement(frames, -1)
    require(result["heading"] == 55091 and result["result"] == "outside_motion",
            "Incident changed")
    result.update(shot=6, case="Rathian B", side="right", reaction=shot["strafe"]["reaction"],
                  lost=shot["lost"], samples=frames)
    return result


def direction(samples, side):
    frames = []
    wanted = 32768 if side == 1 else 0
    matching = conflicting = 0
    for _, _, tick, act, angle, strength, pos, quat, heading in samples:
        if act not in ([16, 0], [16, 1]) or tick > 20:
            break
        x, y, z, w = quat
        theta = heading*tau/65536
        require(abs(1-2*(y*y+z*z)-cos(theta)) < .005 and
                abs(2*(x*z-w*y)+sin(theta)) < .005, "Quaternion and heading disagree")
        frames.append((tick, heading, pos))
        if 3 <= tick < 19 and strength >= 50 and (angle+8192) % 32768 < 16384:
            if (angle-wanted+8192) % 65536 < 16384:
                matching += 1
            else:
                conflicting += 1
    if not frames:
        return dict(result="unobserved", matching=0, conflicting=0)
    move = movement(frames, side)
    move.update(matching=matching, conflicting=conflicting)
    if conflicting or move["result"] == "outside_motion":
        # Preserve a compact sequence for the ambiguous cases. Stick readings
        # are instantaneous samples, not a claim about the tick that applied them.
        x, _, z = frames[0][2]
        sequence = []
        for _, _, tick, _, angle, strength, pos, _, _ in samples[:len(frames)]:
            signed = side*((pos[0]-x)*cos(theta)-(pos[2]-z)*sin(theta))
            event = [tick, angle, strength, round(signed, 2)]
            if not sequence or sequence[-1] != event:
                sequence.append(event)
        move["tick_angle_strength_travel"] = sequence
    if move["result"] == "confirmed" and not matching:
        move["result"] = "unverified_input"
    return move


def trial(folder, case, *, revised=False):
    path = folder/f"great_26_3_NewFieldStrafe90Cue{case}0-807-1.json"
    run = inspect(path, 807, 26, case, recorder=HANDOFF if revised else RECORDER)
    data = json.loads(path.read_text())
    if revised:
        require(data["handoff_hash"] == POLICY, "Wrong pivot policy")
    side = CASES[case]
    require(data["case"] == case and all(s[3] == side for s in data["strafes"]), "Wrong side")
    require(run["max_root_drift"] == 0 and run["settled_tip"] <= .1, "Plant slipped")
    if case.startswith("Fixed"):
        require(run["pivoted"] == 0, "Unexpected pivot during fixed test")
    log = path.with_suffix(".log").read_text(errors="replace")
    frames = re.findall(r"\[moves\] (\d+) pl \w+ is 0010:000 ", log)
    commands = re.findall(r"\[control\] (STICK_(?:LEFT|RIGHT) \d+) at frame (\d+)", log)
    launches = []
    for shot in run["launches"]:
        move = shot["strafe"]
        if move:
            samples = [s for s in data.get("samples", []) if s[1] == shot["shot"]]
            obs = direction(samples, side)
        else:
            obs = dict(result="no_request", matching=0, conflicting=0)
        obs.update(shot=shot["shot"], lost=shot["lost"], hit=shot["hit"])
        if obs["conflicting"]:
            require(len(frames) == len(run["launches"]), "Ambiguous release log")
            at = int(frames[shot["shot"]-1])
            obs["launch_frame"] = at
            obs["axis_commands"] = [[int(t)-at, cmd] for cmd, t in commands if -10 <= int(t)-at <= 12]
        if not move:
            first = next(r for r in data["rows"] if r[4][1] == shot["shot"])
            obs["initial_action"] = first[1]
        if move and "reaction" in move:
            obs["reaction"] = move["reaction"]
        start = next((r[0] for r in data["rows"] if r[4][0] == shot["draw"] and r[2] in (1, 2)), None)
        previous = [cmd for cmd in data["inputs"] if start is not None and start <= cmd[0] < shot["at"]
                    and len(cmd) == 2 and cmd[1].split()[0] in ("STICK_LEFT", "STICK_RIGHT")]
        if previous:
            t, command = previous[-1]
            obs["last_pivot"] = dict(command=command, before_release=round(shot["at"]-t, 3),
                                     switched=command.startswith("STICK_RIGHT" if side == 1 else "STICK_LEFT"))
        launches.append(obs)
    return dict(case=case, side="left" if side == 1 else "right", outcome=run["outcome"],
                plants=run["plants"], pivoted=run["pivoted"], ready=run["timing"]["ready"],
                root_drift=run["max_root_drift"], settled_tip=run["settled_tip"], launches=launches)


def collect(folder, field, control):
    require((folder/"direction90.py").read_bytes() == instrument((field/"field90.py").read_bytes()),
            "Recorder mismatch")
    fixtures = native_checks(control, folder/"validation.json")
    report = json.loads((folder/"validation.json").read_text())
    for slide in report["slides"]:
        require(any(test.startswith(slide["main_slide"][2:]+": Rathian yaw 55091,")
                    for test in report["tests"]), "Missing direction replay")
    runs = [trial(folder, case) for case in CASES]
    require((folder/"handoff"/"handoff90.py").read_bytes() == handoff((field/"field90.py").read_bytes()),
            "Revised recorder mismatch")
    revised = [trial(folder/"handoff", case, revised=True) for case in CASES if case.startswith("Pivot")]
    return dict(build=IMAGE, recorder=RECORDER, revised_recorder=HANDOFF, policy=POLICY,
                native_contacts=len(fixtures), incident=incident(field),
                fixed=summary(runs[:2]), pivot=summary(runs[2:]), revised=summary(revised))


def summary(runs):
    shots = [shot for run in runs for shot in run["launches"]]
    return dict(results=dict(Counter(s["result"] for s in shots)),
                conflicts=sum(bool(s["conflicting"]) for s in shots),
                switched=sum(s.get("last_pivot", {}).get("switched", False) for s in shots),
                runs=runs)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("folder", "field", "control", "output"):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    result = collect(args.folder, args.field, args.control)
    args.output.write_bytes((json.dumps(result, indent=2)+"\n").encode())
    for group in ("fixed", "pivot", "revised"):
        print(group, result[group]["results"], "conflicts", result[group]["conflicts"])
