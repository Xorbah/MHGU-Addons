"""Compare post-release Guild defense against the same-build Tempo cohort."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

from audit_greatbow_roster import require
from audit_greatbow_tempo import compare, distance, inspect as tempo_run, metrics as tempo_metrics
from greatbow_diablos import RUSHES
from greatbow_escape import EscapeHunter
from greatbow_escape_recorder import CONTROLLER, RECORDER, TEMPO


def annotate(run, events):
    samples = {s["shot"]: s for s in run["exit_samples"]}
    for shot in samples.values():
        shot.update(rush=tuple(shot["motion"]) in RUSHES, escape_plan=False, roll_requests=[])
    for t, event, *args in events:
        if event not in ("escape plan", "escape roll"):
            continue
        number, tick, side = args
        shot = samples.get(number)
        require(shot and -.1 <= t-shot["at"] <= 2, "Unmatched escape input")
        if event == "escape plan":
            require(not shot["escape_plan"] and not shot["requested"] and 1 <= tick <= 14,
                    "Invalid escape plan")
            shot["escape_plan"] = True
        else:
            require(shot["escape_plan"] and (tick == 0 or tick >= 18)
                    and len(shot["roll_requests"]) < 2, "Invalid escape roll")
            shot["roll_requests"].append([round(t-shot["at"], 3), tick, side])
    return run


def replay(run, data):
    """Replay the first recovery decision, never the outcome, using past observations only."""
    hunter = EscapeHunter(1002)
    samples = {s["shot"]: s for s in run["exit_samples"]}
    for a, b in zip(data["rows"], data["rows"][1:]):
        if b[4][1] > a[4][1]:
            samples[b[4][1]]["release_hp"] = b[5]
    poses = iter(data["poses"])
    upcoming = next(poses, None)
    pose = None
    for row in data["rows"]:
        now, action, phase, tick, counts = row[:5]
        x, y, z, mx, _, mz = row[10]
        present = bool(row[5] and row[6] and row[8] and row[8] == row[9])
        hunter.observe(now, tuple(row[18]), mx, mz, present)
        while upcoming and upcoming[0] <= now:
            pose, upcoming = upcoming, next(poses, None)
        shot = samples.get(counts[1])
        if not shot:
            continue
        if row[5] < shot["release_hp"] and "first_loss" not in shot and now-shot["at"] <= 2:
            shot["first_loss"] = round(now-shot["at"], 3)
        if (not present or phase != 4 or not 1 <= tick <= 14 or
                tuple(action) not in ((16, 0), (16, 1)) or "replay" in shot):
            continue
        age = now-pose[0] if pose and pose[1] == counts[0] else None
        points = {int(k): v for k, v in pose[5].items()} if age is not None and age <= .25 else {}
        hunter.pose(pose[4] if points else (mx, 0, mz), y, points)
        hunter.after_shot(now, phase, tick, counts[1], tuple(action), distance(row), row[7], mx-x, mz-z)
        shot["replay"] = dict(planned=hunter.escape is not None and hunter.escape[0] == counts[1],
                              tick=tick, pose_age=round(age, 3) if points else None)
    return run


def inspect(path, escape, *, shorter=False, release108=False, evade108=False):
    run = tempo_run(path, True, escape=escape, shorter=shorter, release108=release108, evade108=evade108)
    data = json.loads(path.read_text())
    return replay(annotate(run, data["events"]), data)


def outcomes(shots):
    full = [s for s in shots if s["complete"]]
    lost = sum(s["lost"] for s in full)
    return dict(shots=len(shots), complete=len(full), lost=lost,
                mean_loss=round(lost/len(full), 2) if full else None,
                hurt=sum(s["lost"] > 0 for s in full), heavy=sum(s["heavy"] for s in full),
                steps=sum(s["step"] for s in full), rolls=sum(s["rolled"] for s in full),
                attempts=sum(bool(s["roll_requests"]) for s in full),
                confirmed=sum(bool(s["roll_requests"]) and s["rolled"] for s in full))


def metrics(runs):
    group = tempo_metrics(runs)
    shots = [s for r in runs for s in r["exit_samples"]]
    flagged = [s for s in shots if s.get("replay", {}).get("planned")]
    group["escape"] = dict(replay_flagged=len(flagged),
                           replay_heavy=sum(s["heavy"] and s["complete"] for s in flagged),
                           rush=outcomes([s for s in shots if s["rush"]]),
                           other=outcomes([s for s in shots if not s["rush"]]),
                           planned=outcomes([s for s in shots if s["escape_plan"]]))
    return group


def collect(base, folder):
    require(sha256(Path(__file__).with_name("greatbow_escape.py").read_bytes()).hexdigest() == CONTROLLER,
            "Changed replay controller")
    return compare(base, folder, "Tempo", "Escape", inspect, metrics,
                   dict(baseline=TEMPO, controller=CONTROLLER, recorder=RECORDER))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("baseline", "folder", "output"):
        parser.add_argument(field, type=Path)
    args = parser.parse_args()
    report = collect(args.baseline, args.folder)
    args.output.write_bytes((json.dumps(report, indent=2)+"\n").encode())
    print(json.dumps(report["groups"], indent=2))
