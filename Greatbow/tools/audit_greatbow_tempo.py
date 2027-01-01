"""Compare same-build Guild hunts with and without the tempo controller."""
import argparse
from collections import Counter
import json
from math import dist, hypot
from pathlib import Path
from statistics import median

from audit_greatbow_power import describe, inspect as inspect_power
from audit_greatbow_range import POWER, POWER_FEEDBACK
from audit_greatbow_roster import require
from greatbow_diablos import RECOVERIES
from greatbow_punish import READY
from greatbow_tempo import NEAR, FAR
from greatbow_tempo_recorder import CONTROLLER, RANGE, RECORDER


def distance(row):
    x, _, z, u, _, v = row[10]
    return hypot(u-x, v-z)


def band(gap):
    return "close" if gap < NEAR else "middle" if gap <= FAR else "far"


def engagement(rows, *, ready_only=True):
    """Visible same-area time, optionally restricted to action-ready samples."""
    times = Counter()
    for a, b in zip(rows, rows[1:]):
        if not (a[5] and a[8] and a[8] == a[9] and a[18][0] != 6 and
                a[18] != [0, 7] and abs(a[10][1]-a[10][4]) <= 145):
            continue
        if ready_only and not (a[5] >= 35 and not a[2] and tuple(a[1]) in READY and
                               a[12] and a[7] >= 380):
            continue
        dt = b[0]-a[0]
        if 0 < dt <= .45:
            times[band(distance(a))] += dt
    return {key: round(times[key], 3) for key in ("close", "middle", "far")}


def settled_drift(rows):
    """Keep the original whole-pull drift metric and separately check after tick zero."""
    first = {}
    peak = 0.
    for r in rows:
        if r[1] != [16, 2] or r[2] not in (2, 3) or (r[2] == 2 and r[3] == 0):
            continue
        anchor = first.setdefault(r[4][0], r[23])
        peak = max(peak, dist(anchor, r[23]))
    return round(peak, 4)


def annotate(run, data):
    rows = data["rows"]
    run["ready_seconds"] = engagement(rows)
    run["ground_seconds"] = engagement(rows, ready_only=False)
    run["after_tick_zero"] = settled_drift(rows)
    run["spacing"] = dict(Counter(e[1] for e in data.get("spacing", [])))
    turns = [e for e in data["events"] if e[1] == "turn input"]
    starts = {b[4][0]: b for a, b in zip(rows, rows[1:]) if b[4][0] > a[4][0]}
    released = {s["draw"]: s for s in run["exit_samples"]}
    for plant in run["plants"]:
        start = starts[plant["draw"]]
        plant["distance"] = round(distance(start))
        decision = plant["decision"]
        if decision:
            early, _, low, high = RECOVERIES[decision[2][1]]
            plant["opening"] = ("earlier" if decision[3] < early else
                                "extended range" if not low <= decision[4] <= high else "regular")
        else:
            match = next((t for t in turns if 0 <= start[0]-t[0] <= 1.2), None)
            plant["opening"] = "settled turn" if match else "other"
            if match:
                turns.remove(match)
        shot = released.get(plant["draw"])
        if shot:
            shot["opening"] = plant["opening"]
    run["unmatched_turns"] = len(turns)
    return run


def inspect(path, tempo, *, escape=False, shorter=False, release108=False, evade108=False):
    run = inspect_power(path, True, tempo=tempo, escape=escape, shorter=shorter, release108=release108, evade108=evade108)
    return annotate(run, json.loads(path.read_text()))


def metrics(runs):
    group = describe(runs)
    totals = Counter()
    actions = Counter()
    ground = Counter()
    for run in runs:
        totals.update(run["ready_seconds"])
        ground.update(run["ground_seconds"])
        actions.update(run["spacing"])
    ready = sum(totals.values())
    shots = [s for r in runs for s in r["exit_samples"]]
    plants = [p for r in runs for p in r["plants"]]
    group["tempo"] = dict(
        ready_seconds={k: round(v, 2) for k, v in totals.items()},
        after_tick_zero=max(r["after_tick_zero"] for r in runs),
        middle_pct=round(100*totals["middle"]/ready, 1) if ready else None,
        ground_seconds={k: round(v, 2) for k, v in ground.items()},
        ground_middle_pct=round(100*ground["middle"]/sum(ground.values()), 1) if sum(ground.values()) else None,
        actions=dict(actions),
        plant_median=median(p["distance"] for p in plants) if plants else None,
        release_median=median(s["distance"] for s in shots) if shots else None,
        plants_by_range=dict(Counter(band(p["distance"]) for p in plants)),
        releases_by_range=dict(Counter(band(s["distance"]) for s in shots)),
        hits_by_range=dict(Counter(band(s["distance"]) for s in shots if s["hit"])),
        releases_per_area_min=round(60*len(shots)/group["combat_seconds"], 3),
        direct_per_area_min=round(60*group["linked"]["total"]/group["combat_seconds"], 2),
        median_quest_rate=round(median(60*len(r["exit_samples"])/r["health"]["seconds"] for r in runs), 3),
        openings={})
    for name in sorted({p["opening"] for p in plants}):
        subset = [p for p in plants if p["opening"] == name]
        windows = [s for s in shots if s["opening"] == name and s["complete"]]
        group["tempo"]["openings"][name] = dict(
            post_shot_samples=len(windows), post_shot_lost=sum(s["lost"] for s in windows),
            post_shot_hurt=sum(s["lost"] > 0 for s in windows),
            plants=len(subset), releases=sum(p["released"] for p in subset),
            hits=sum(p["hit"] for p in subset), hurt=sum(p["damage_taken"] > 0 for p in subset))
    return group


def compare(base, folder, control, trial, read, summarize, hashes):
    runs, groups, excluded = [], {}, []
    for root, name in ((base, control), (folder, trial)):
        current = []
        for quest, area, tag, weapon, stage in json.loads((root/"cohort.json").read_text()):
            require((quest, area, weapon, stage) == (1002, 0, 26, 22), "Unexpected setup")
            run = read(root/f"great_26_3_{tag}-1002-1.json", name == trial)
            require(not run["ammo"]["nonpreferred_first_stack"], "Wrong coating")
            current.append(run)
        require(len(current) == len({r["tag"] for r in current}) == 6, "Incomplete cohort")
        groups[name] = summarize(current)
        runs.extend(current)
    require(all(r["policies"] == runs[0]["policies"] for r in runs), "Changed shared inputs")
    tags = {r["tag"] for r in runs}
    for path in sorted(folder.glob("great_26_3_*-1.json")):
        if path.stem in tags:
            continue
        d = json.loads(path.read_text())
        if d["end"] in ("preparation", "approach") and not d["rows"][-1][4][0]:
            excluded.append(dict(tag=path.stem, end=d["end"]))
        else:
            r = read(path, True)
            require(r["ammo"]["nonpreferred_first_stack"], "Unexplained exclusion")
            excluded.append(dict(tag=path.stem, end=r["outcome"], ammo=r["ammo"], net_hp=r["net_hp"]))
    return dict(build=POWER, feedback=POWER_FEEDBACK, **hashes,
                groups=groups, runs=runs, exclusions=excluded)


def collect(base, folder):
    return compare(base, folder, "Power", "Tempo", inspect, metrics,
                   dict(baseline=RANGE, controller=CONTROLLER, recorder=RECORDER))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("baseline", "folder", "output"):
        parser.add_argument(field, type=Path)
    args = parser.parse_args()
    report = collect(args.baseline, args.folder)
    args.output.write_bytes((json.dumps(report, indent=2)+"\n").encode())
    print(json.dumps(report["groups"], indent=2))
