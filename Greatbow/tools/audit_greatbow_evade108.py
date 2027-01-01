"""Compare post-shot responses at the same calibrated Guild draw and power."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from math import hypot
from greatbow_evade108 import EvadeHunter
from pathlib import Path

from audit_greatbow_draw import native_checks
from audit_greatbow_range import DRAW108, DRAW108_FEEDBACK
from audit_greatbow_release108 import inspect as release_run, metrics as release_metrics
from audit_greatbow_roster import require
from audit_greatbow_tempo import compare
from greatbow_evade108_recorder import BASE, CONTROLLER, RECORDER, RELEASE
from greatbow_field_tactics import STICKS


def check_defenses(shots, data):
    """Match a decision to its shot and exact issued command, separately from execution."""
    by_number = {s["shot"]: s for s in shots}
    sent = Counter((t, tuple(cmd)) for t, *cmd in data["inputs"])
    for shot in shots:
        shot["responses"] = []
    for row in data["defenses"]:
        t, number, phase, tick, kind, gap, closing, stamina, commands = row
        shot = by_number.get(number)
        require(shot and -.10 <= t-shot["at"] <= 2 and phase in (0, 4),
                "Defense outside post-shot window")
        key = t, tuple(commands)
        require(sent[key] > 0, "Missing defensive input")
        sent[key] -= 1
        if kind == "step":
            require(phase == 4 and 1 <= tick < 18 and commands == ["B 5"]
                    and stamina >= 150, "Invalid recoil step")
        else:
            require(kind in ("align", "roll", "flank") and commands
                    and commands[0].split()[0] in {"STICK_"+s for s in STICKS},
                    "Unknown evasion")
            if kind == "align":
                require(phase == 4 and 14 <= tick < 18, "Invalid alignment")
            else:
                require(phase == 0 or tick >= 18, "Premature roll or flank")
            require(commands[1:] == (["B 7 1"] if kind == "roll" else [])
                    and (kind != "roll" or stamina >= 150), "Invalid roll input")
        shot["responses"].append([round(t-shot["at"], 3), *row[2:]])
    for shot in shots:
        counts = Counter(v[3] for v in shot["responses"])
        require(counts["step"] <= 1 and counts["roll"] <= 2, "Repeated evasion")


def replay_first(shots, rows):
    """Replay up to the first post-shot decision only, with no simulated outcomes."""
    hunter = EvadeHunter(1002)
    by_number = {s["shot"]: s for s in shots if s["rush"]}
    for row in rows:
        now, action, phase, tick, counts = row[:5]
        x, _, z, mx, _, mz = row[10]
        present = bool(row[5] and row[6] and row[8] and row[8] == row[9])
        hunter.observe(now, tuple(row[18]), mx, mz, present)
        shot = by_number.get(counts[1])
        if (not shot or "initial_response" in shot or not present or phase != 4
                or not 1 <= tick <= 14 or action not in ([16, 0], [16, 1])):
            continue
        # Side selection doesn't affect the first step vs wait decision.
        dx, dz = mx-x, mz-z
        cmd = hunter.after_shot(now, phase, tick, counts[1], tuple(action),
                                hypot(dx, dz), row[7], dx, dz)
        response = hunter.evade(now, phase, tick, counts[1], tuple(action), row[7],
                                row[24], dx, dz)
        if cmd or (response and "B 5" in response[1]):
            choice = "step"
        elif hunter.watch:
            choice = "track"
        else:
            choice = "defer"
        shot["initial_response"] = choice


def inspect(path, revised):
    run = release_run(path, True, evade108=revised)
    data = json.loads(path.read_text())
    replay_first(run["exit_samples"], data["rows"])
    if revised:
        check_defenses(run["exit_samples"], data)
    for shot in run["exit_samples"]:
        shot["first_heavy"] = None
        for a, b in zip(data["rows"], data["rows"][1:]):
            if a[0] < shot["at"]:
                continue
            if b[0] > shot["at"]+2 or b[4][1] != shot["shot"] or not a[5]:
                break
            if a[5]-b[5] >= 30:
                shot["first_heavy"] = round(b[0]-shot["at"], 3)
                break
        require(shot["heavy"] == (shot["first_heavy"] is not None), "Heavy hit mismatch")
    return run


def exposure(shots):
    # Count actual actions in the recorded window. A roll request alone
    # does not imply the native roll action was ever entered.
    return dict(shots=len(shots), heavy=sum(s["heavy"] for s in shots),
                hit=sum(s["lost"] > 0 for s in shots),
                lost=sum(s["lost"] for s in shots),
                steps=sum(s["step"] for s in shots), rolls=sum(s["rolled"] for s in shots))


def metrics(runs):
    group = release_metrics(runs)
    shots = [s for r in runs for s in r["exit_samples"]]
    complete = [s for s in shots if s["complete"]]
    heavy = [s["first_heavy"] for s in complete if s["heavy"]]
    watched = [s for s in shots if s.get("responses")]
    group["defense"] = dict(
        rush=exposure([s for s in complete if s["rush"]]),
        other=exposure([s for s in complete if not s["rush"]]),
        previous_policy_flag=exposure([s for s in complete if s.get("replay", {}).get("planned")]),
        before_600ms=sum(t < .6 for t in heavy), later=sum(t >= .6 for t in heavy),
        steps=sum(s["step"] for s in complete), rolls=sum(s["rolled"] for s in complete),
        heavy_pct=round(100*len(heavy)/len(complete), 1) if complete else None,
        first_response=dict(Counter(s.get("initial_response", "unobserved")
                                    for s in shots if s["rush"])),
        response_shots=len(watched),
        commands=dict(Counter(v[3] for s in watched for v in s["responses"])))
    return group


def collect(base, folder, draw_validation, power_validation):
    for name, digest in (("release108", RELEASE), ("evade108", CONTROLLER)):
        path = Path(__file__).with_name(f"greatbow_{name}.py")
        require(sha256(path.read_bytes()).hexdigest() == digest, "Changed controller")
    native = native_checks(power_validation, draw_validation)
    report = compare(base, folder, "Release108", "Evade108", inspect, metrics,
                     dict(baseline=RELEASE, baseline_recorder=BASE, controller=CONTROLLER, recorder=RECORDER))
    report.update(build=DRAW108, feedback=DRAW108_FEEDBACK, native_contacts=native)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("baseline", "folder", "draw_validation", "power_validation", "output"):
        parser.add_argument(field, type=Path)
    args = parser.parse_args()
    report = collect(args.baseline, args.folder, args.draw_validation, args.power_validation)
    args.output.write_bytes((json.dumps(report, indent=2)+"\n").encode())
    print(json.dumps(report["groups"], indent=2))
