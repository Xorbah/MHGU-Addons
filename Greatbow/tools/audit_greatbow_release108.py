"""Audit the calibrated release input on the same 108-tick Guild build."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from audit_greatbow_draw import inspect as draw_run, metrics as draw_metrics, native_checks
from audit_greatbow_range import DRAW108, DRAW108_FEEDBACK
from audit_greatbow_roster import require
from audit_greatbow_tempo import compare
from greatbow_release108 import hold_frames, ticks_left
from greatbow_release108_recorder import BASE, CONTROLLER, ESCAPE, RECORDER


def check_renewals(data, *, clock=ticks_left):
    """Match every renewal to a separate input, including interrupted draws."""
    sent = Counter((t, commands[0]) for t, *commands in data["inputs"]
                   if len(commands) == 1 and commands[0].startswith("R ")
                   and len(commands[0].split()) == 2)
    observed = Counter()
    for t, draw, phase, marker, left, frames in data["renewals"]:
        require(draw > 0 and phase in (1, 2) and left == clock(phase, marker)
                and 0 < frames == hold_frames(left), "Unexpected hold renewal")
        observed[t, f"R {frames}"] += 1
    require(sent == observed, "Release inputs disagree with renewal log")
    return sum(observed.values())


def annotate(run, rows):
    ready, arts = {}, set()
    for a, b in zip(rows, rows[1:]):
        draw = b[4][0]
        if b[2] == 3:
            ready[draw] = max(ready.get(draw, 0), b[3])
        if any(sum(b[29][i:i+3]) > sum(a[29][i:i+3]) for i in (0, 3)):
            arts.add(draw)
    for shot in run["exit_samples"]:
        draw = shot["draw"]
        shot["last_ready_tick"] = ready.get(draw)
        if draw in arts:
            shot["release_type"] = "art"
        elif ready.get(draw, 0) >= 7:
            shot["release_type"] = "late"
        elif shot["motion_value"] == 195:
            shot["release_type"] = "precision"
        else:
            # A missing ready sample cannot distinguish early queueing from lateness.
            shot["release_type"] = "unresolved"
    counts = Counter(s["release_type"] for s in run["exit_samples"])
    require(counts["precision"] == run["precision"] and counts["art"] == run["art_samples"]
            and sum(counts.values()) - counts["art"] == run["ordinary"], "Release count mismatch")
    return run


def inspect(path, revised, *, evade108=False):
    run = draw_run(path, True, release108=revised, evade108=evade108)
    data = json.loads(path.read_text())
    if revised:
        run["renewals"] = check_renewals(data)
    return annotate(run, data["rows"])


def metrics(runs):
    group = draw_metrics(runs)
    types = Counter(s["release_type"] for r in runs for s in r["exit_samples"])
    n = sum(r["ordinary"] for r in runs)
    group["release_timing"] = dict(ordinary=n, precision=types["precision"], late=types["late"],
                                   unresolved=types["unresolved"], arts=types["art"],
                                   precision_pct=round(100*types["precision"]/n, 1) if n else None)
    ordinary = [s for r in runs for s in r["exit_samples"] if s["release_type"] != "art"]
    linked = [s["hp_drop"] for s in ordinary if s["hit"] and s["hp_drop"] is not None]
    group["ordinary_damage"] = dict(hits=sum(s["hit"] for s in ordinary), linked=len(linked),
                                    total=sum(linked), per_min=round(60*sum(linked)/group["seconds"], 2),
                                    per_area_min=round(60*sum(linked)/group["combat_seconds"], 2))
    return group


def collect(base, folder, power_validation):
    for name, digest in (("escape", ESCAPE), ("release108", CONTROLLER)):
        path = Path(__file__).with_name(f"greatbow_{name}.py")
        require(sha256(path.read_bytes()).hexdigest() == digest, "Changed input controller")
    native = native_checks(power_validation, base/"draw108"/"validation.json")
    report = compare(base, folder, "Draw108", "Release108", inspect, metrics,
                     dict(baseline=ESCAPE, baseline_recorder=BASE, controller=CONTROLLER, recorder=RECORDER))
    report.update(build=DRAW108, feedback=DRAW108_FEEDBACK, native_contacts=native)
    for run in report["runs"]:
        if run["arm"] == "Escape":
            run["arm"] = "Draw108"
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("baseline", "folder", "power_validation", "output"):
        parser.add_argument(field, type=Path)
    args = parser.parse_args()
    report = collect(args.baseline, args.folder, args.power_validation)
    args.output.write_bytes((json.dumps(report, indent=2)+"\n").encode())
    print(json.dumps(report["groups"], indent=2))
