"""Compare the Diablos sight trial with the previous exit controller."""
import argparse
from collections import Counter
import json
from math import hypot
from pathlib import Path
import re

from audit_greatbow_diablos import BUILDS, FEEDBACK
from audit_greatbow_exit import OPENINGS, account_exit, region, totals, trial
from audit_greatbow_handling import measure_guild
from audit_greatbow_openings import account
from audit_greatbow_roster import require
from greatbow_exit_recorder import CONTROLLER as EXIT
from greatbow_sight import TAIL, WINGS, visible_target
from greatbow_sight_recorder import CONTROLLER, RECORDER


def digging(motion, height):
    return tuple(motion) in ((6, 0), (6, 10), (6, 11), (0, 7)) or height > 325


def forecast_results(rows, events):
    """Score only after the fact. Do not look across faints, areas or lost samples."""
    outcomes = []
    for t, event, distance in (e for e in events if e[1] == "burrow risk"):
        start = next(i for i, b in enumerate(rows) if b[0] >= t-.001)
        area = rows[start][8]
        stop, last = "unknown", t
        for b in rows[start:]:
            if (not b[5] or not area or b[8] != area or b[9] != area or b[0]-last > .45):
                break
            last = b[0]
            if last-t > 4.8:
                stop = "no_dig"
                break
            if digging(b[18], b[10][1]-b[10][4]):
                stop = "dig"
                break
        outcomes.append(dict(at=t, distance=distance, observed=stop, seconds=round(last-t, 3)))
    return outcomes


def edge_check(hunter, origin, points):
    """Replay nearby shaft and wing offsets with the same range and blocker checks."""
    distance = hypot(origin[0]-hunter[0], origin[2]-hunter[2])
    pick, _ = visible_target(hunter, origin, points)
    result = dict(distance=round(distance), close=distance < 420,
                  choice=pick[0] if pick else None, alternative=None)
    if pick:
        return result
    for bone in (*TAIL, *WINGS):
        if bone not in points:
            continue
        x, y, z = points[bone]
        dx, dz = x-hunter[0], z-hunter[2]
        gap = hypot(dx, dz)
        if gap < 1:
            continue
        width = 35 if bone in TAIL else 50
        for offset in (-width, width):
            point = (x+offset*dz/gap, y, z-offset*dx/gap)
            choice, _ = visible_target(hunter, origin, {**points, bone: point})
            if choice and choice[0] == bone:
                result["alternative"] = [bone, offset]
                return result
    return result


def replay_pose(shot, poses, rows):
    # These snapshots are rounded and slower than the actual decision loop.
    for t, draw, phase, _, origin, joints in reversed(poses):
        if draw == shot["draw"] and phase == 2 and 0 <= shot["at"]-t <= .35:
            row = min(rows, key=lambda r: abs(r[0]-t))
            if abs(row[0]-t) <= .1 and row[4][0] == draw:
                return edge_check(row[10][:3], origin, {int(k): v for k, v in joints.items()})
    return None


def inspect_sight(path):
    m = re.fullmatch(r"great_26_3_NewFieldPrecisionCueSight([A-Z])0-1002-1", path.stem)
    d = json.loads(path.read_text())
    require(m and d["openings_hash"] == OPENINGS and d["exit_hash"] == EXIT and
            d["sight_hash"] == CONTROLLER, "Unexpected sight trial")
    r, rows = measure_guild(path, "Sight", m[1], 1002, BUILDS["Precision"], FEEDBACK,
                            False, recorder=RECORDER)
    account(r, rows, d["events"])
    account_exit(r, d, path)
    r["predictions"] = forecast_results(rows, d["events"])
    # The previous recorder did not log lane checks. Keep the new sampler
    # aligned with the corresponding aim calls, including aborted draws.
    lanes = [lane for lane in d["lanes"] if lane[1] >= 0]
    require(len(lanes) == len(d["aim_log"]), "Lost aim sample")
    late = {}
    for (t, tick, choice, blocked), (draw, observed, target, _, _) in zip(lanes, d["aim_log"]):
        require(observed == tick and target in (None, choice), "Inconsistent aim sample")
        if tick >= 90:
            late[draw] = dict(at=t, tick=tick, choice=choice, selected=target, blocked=blocked)
    plants = {b[4][0]: b for a, b in zip(rows, rows[1:]) if b[4][0] > a[4][0]}
    checks = [(t, target) for t, tick, target, _ in d["lanes"] if tick == -1]
    for shot in r["exit_samples"]:
        start = plants[shot["draw"]]
        shot["plant_motion"] = start[18]
        # A recovery check is optional. Never attribute a stale or future one.
        shot["plant_check"] = next((dict(at=t, target=region(bone))
                                    for t, bone in reversed(checks) if 0 <= start[0]-t <= .45), None)
        shot["pose_replay"] = replay_pose(shot, d["poses"], rows)
        sample = late.get(shot["draw"])
        shot["last_check"] = sample
        if sample:
            require(sample["at"] <= shot["at"] and region(sample["selected"]) == shot["last_aim"],
                    "Late check belongs to a different release")
    r["sidesteps"] = sum(e[1] == "seek lane" for e in d["events"])
    r["before_plant"] = sum(tick == -1 for _, tick, _, _ in d["lanes"])
    r["blocked_samples"] = sum(bool(blocked) for _, _, _, blocked in d["lanes"])
    r["occluders"] = dict(Counter(str(obstacle) for _, _, _, blocked in d["lanes"]
                                  for _, obstacle in blocked))
    require(all(not any(target == bone for bone, _ in blocked)
                for _, _, target, blocked in d["lanes"]), "Selected obstructed joint")
    return r


def summary(runs):
    group = totals(runs)
    shots = [s for r in runs for s in r["exit_samples"]]
    burrows = [s for s in shots if digging(s["motion"], s["height_difference"])]
    group["burrow_releases"] = len(burrows)
    group["burrow_misses"] = sum(not s["hit"] for s in burrows)
    group["confirmed_parts"] = sum(s["part"] is not None for s in shots)
    group["tail_groups"] = sum(s["part"] == 7 for s in shots)
    group["foot_groups"] = sum(s["part"] in (3, 4) for s in shots)
    if runs[0]["arm"] == "Sight":
        group["plant_targets"] = dict(Counter(
            s["plant_check"]["target"] if s["plant_check"] else "untracked" for s in shots))
        poses = [s["pose_replay"] for s in shots if s["pose_replay"]]
        group["pose_replay"] = dict(samples=len(poses), close=sum(p["close"] for p in poses),
                                    no_choice=sum(p["choice"] is None for p in poses),
                                    newly_open=sum(p["alternative"] is not None for p in poses))
        group["center_reasons"] = dict(Counter(
            "pivot_limit" if s["last_check"]["choice"] else
            "blocked_candidate" if s["last_check"]["blocked"] else "no_candidate"
            for s in shots if s["last_aim"] == "center"))
        group["predictions"] = dict(Counter(x["observed"] for r in runs for x in r["predictions"]))
        for key in ("before_plant", "sidesteps", "blocked_samples"):
            group[key] = sum(r[key] for r in runs)
        group["occluders"] = dict(sum((Counter(r["occluders"]) for r in runs), Counter()))
    return group


def collect(base, folder):
    groups, runs, excluded = {}, [], []
    for root, name in ((base, "Exit"), (folder, "Sight")):
        current = []
        for q, area, tag, weapon, stage in json.loads((root/"cohort.json").read_text()):
            require((q, area, weapon, stage) == (1002, 0, 26, 22), "Unexpected setup")
            path = root / f"great_26_3_{tag}-1002-1.json"
            r = inspect_sight(path) if name == "Sight" else trial(path, True)
            require(not r["ammo"]["nonpreferred_first_stack"], "Uncoated shot")
            current.append(r)
        require(len(current) == len({r["tag"] for r in current}) == 6, "Incomplete cohort")
        groups[name] = summary(current)
        runs.extend(current)
    require(all(r["policies"] == runs[0]["policies"] for r in runs), "Changed shared controllers")
    included = {r["tag"] for r in runs}
    for p in sorted(folder.glob("great_26_3_*-1.json")):
        if p.stem in included:
            continue
        d = json.loads(p.read_text())
        if d["end"] in ("preparation", "approach") and not d["rows"][-1][4][0]:
            excluded.append(dict(tag=p.stem, end=d["end"]))
        else:
            r = inspect_sight(p)
            require(r["ammo"]["nonpreferred_first_stack"], "Unexplained exclusion")
            excluded.append(dict(tag=p.stem, end=r["outcome"], ammo=r["ammo"], net_hp=r["net_hp"]))
    return dict(controller=CONTROLLER, recorder=RECORDER, groups=groups, runs=runs, exclusions=excluded)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("folder", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    report = collect(args.baseline, args.folder)
    args.output.write_bytes((json.dumps(report, indent=2)+"\n").encode())
    print(json.dumps(report["groups"], indent=2))
