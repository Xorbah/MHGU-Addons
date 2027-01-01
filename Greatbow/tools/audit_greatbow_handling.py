"""Compare the handling trial with matched precision damage in solo Guild hunts."""
import argparse
from collections import Counter
import json
from math import dist
from pathlib import Path
import re

from audit_greatbow_competitive import pursuit_stall
from audit_greatbow_high_rank import QUESTS
from audit_greatbow_precision import CONTROLLER, measure_trial
from audit_greatbow_roster import require
from audit_greatbow_survival import (GUILD_HASH, RECORDERS, SURVIVAL, TARGET_HASH,
                                     defense_metrics, rates)

BUILDS = {
    "Precision": "390f0096ae65093c29bd706a8b31124846bade208214712b5005dc9c12ace03c",
    "Force": "051d64a4d8363918d7b87da6e45b40648a2a2033fbbdfb7f5b0354b20b3bf2cd",
    "Handling": "84f068cd77d2261335e67e41708a876961c685c7e51aa00704dda179a46f301b"
}

FEEDBACK = "223cd5ccce6d567d8f9fed4667cd0eeb33e823acb6a63bbf566f8da6d0e3f933"
FORCE_FEEDBACK = "3745ed4a6407beeb6076adcb7c48336cb6eb0b8b0cb47e086dc38f4b65cc416d"


def check_handling(rows, arm):
    """Read native release records once per shot. Use actual ticks, not wall time."""
    quick_recovery = arm in ("Handling", "Force", "Recovery25")
    observed, plants, poses = {}, {}, {}
    last_roll = -100
    recent = set()
    for row in rows:
        phase, tick = row[2:4]
        draw, shot = row[4][:2]
        if row[1] == [1, 6]:
            last_roll = row[0]
        if phase == 1:
            if draw not in plants and row[0] - last_roll <= .75:
                recent.add(draw)
            plants.setdefault(draw, []).append(tick)
        if phase in (2, 3) and row[1] == [16, 2]:
            poses.setdefault(draw, []).append((row[10][:3], row[23], row[22]))
        if phase == 4 and shot and row[31]:
            observed.setdefault(shot, tuple(row[31][:2]))
    # A 14-tick plant skips these animation indices. A sampled skipped index
    # can exclude acceleration, but coarse observations cannot prove it occurred.
    normal = {draw for draw, ticks in plants.items() if any(t % 7 in (2, 4, 6) for t in ticks)}
    samples = [frames for frames in poses.values() if len(frames) > 1]

    def drift(index):
        return round(max((dist(frames[0][index], row[index])
                          for frames in samples for row in frames), default=0), 4)

    recoveries = Counter()
    for motion, duration in observed.values():
        if motion in (207, 228) and arm != "Force":
            raise ValueError("Damage trial in handling comparison")
        if motion in (180, 185, 207, 228) or (arm == "Power" and motion in (190, 195, 200)):
            require(duration in ((24, 18) if quick_recovery else (32, 24)),
                    "Unexpected recovery for this build")
            recoveries[str(duration)] += 1
    return dict(shot_values=dict(Counter(str(m) for m, _ in observed.values())),
                recovery_ticks=dict(recoveries), sampled_plants=len(plants),
                confirmed_normal_plants=len(normal), recent_rolls=len(recent),
                possible_fast_plants=len(recent - normal) if arm in ("Handling", "Force") else 0,
                observed_pulls=len(samples), pivoted=sum(len({f[2] for f in rows}) > 1
                                                        for rows in samples),
                max_root_drift=drift(0), max_tip_drift=drift(1))


def inspect(path, *, require_power=True):
    match = re.fullmatch(r"great_26_3_NewField(Precision|Handling|Force)CueTrial([A-Z])0-(807|1002|1006)-1",
                         path.stem)
    require(match, "Unknown handling trial")
    arm, rep, q = match.groups()
    feedback = FORCE_FEEDBACK if arm == "Force" else FEEDBACK
    r, _ = measure_guild(path, arm, rep, int(q), BUILDS[arm], feedback, require_power)
    return r


def measure_guild(path, arm, rep, q, image, feedback, require_power, *, recorder=None):
    """Validate shared Guild conditions and exact binaries before comparing arms."""
    policy = "Base" if q == 1002 else "Defense"
    d = json.loads(path.read_text())
    log = path.with_suffix(".log").read_text(errors="replace")
    require(d["tag"] == path.stem and d["quest"] == int(q) and d["style"] == 0 and
            d["timed"] and d["setup"]["gear"] == [26, 1, 3], "Wrong participant")
    require(d["precision_hash"] == CONTROLLER and d["guild_hash"] == GUILD_HASH and
            d.get("target_hash") == (TARGET_HASH if int(q) == 1006 else None) and
            d.get("survival_hash") == (SURVIVAL if policy == "Defense" else None),
            "Unexpected Guild policy")
    r = measure_trial(d, log, arm, rep, "precision", 26, True, recorder or RECORDERS[policy],
                      expected_image=image, precision_motion={"Force": 228, "Power": 195}.get(arm, 185),
                      allow_guard=arm == "Guard185")
    r["profile"] = arm.lower()
    r["build"] = image
    if require_power:
        require(not r["ammo"]["nonpreferred_first_stack"], "Wrong coating")
    r["feedback"] = d["setup"]["feedback"]
    require(r["feedback"] == feedback,
            "Unexpected feedback module")
    r.update(check_handling(d["rows"], arm))
    r.update(defense_metrics(d, r["met"]))
    rows = d["rows"]
    # Match the shared_area() denominator, including the hit that caused a faint.
    r["combat_lost"] = sum(max(0, a[5] - b[5]) for a, b in zip(rows, rows[1:])
                           if a[5] and a[8] and a[8] == a[9])
    return r, rows


def collect(folder, *, force=False):
    arms = ("Force",) if force else ("Precision", "Handling")
    quests = QUESTS
    runs = []
    for q, area, group, kind, stage in json.loads((folder/"cohort.json").read_text()):
        require(q in QUESTS and (area, kind, stage) == (0, 26, QUESTS[q][3]), "Wrong hunt")
        runs.append(inspect(folder/f"great_26_3_{group}-{q}-1.json"))
    tags = {r["tag"] for r in runs}
    require(len(tags) == len(runs), "Reused trial")
    require(Counter((r["quest"], r["arm"]) for r in runs) ==
            Counter({(q, arm): 3 for q in quests for arm in arms}), "Incomplete cohort")
    require(all(r["policies"] == runs[0]["policies"] for r in runs), "Different base controllers")
    excluded = []
    for path in sorted(folder.glob("great_26_3_*-1.json")):
        if path.stem in tags:
            continue
        d = json.loads(path.read_text())
        stall = pursuit_stall(d["rows"])
        if stall >= 90 or d["end"] in ("preparation", "approach", "zone", "unload", "error"):
            excluded.append(dict(tag=path.stem, end=d["end"], stall=stall))
        else:
            other = inspect(path, require_power=False)
            require(other["ammo"]["nonpreferred_first_stack"], "Unexplained exclusion")
            excluded.append(dict(tag=path.stem, end=d["end"], reason="wrong coating",
                                 net_hp=other["net_hp"], seconds=other["health"]["seconds"],
                                 ammo=other["ammo"]))
    results = {QUESTS[q][0] if q else "all": {
        arm: rates([r for r in runs if (not q or r["quest"] == q) and r["arm"] == arm])
        for arm in arms} for q in (*quests, None)}
    require(len({r["feedback"] for r in runs}) == 1, "Mixed pivot modules")
    for q in (*quests, None):
        for arm in arms:
            subset = [r for r in runs if (not q or r["quest"] == q) and r["arm"] == arm]
            cell = results[QUESTS[q][0] if q else "all"][arm]
            for key in ("observed_pulls", "pivoted", "recent_rolls", "possible_fast_plants"):
                cell[key] = sum(r[key] for r in subset)
            for key in ("max_root_drift", "max_tip_drift"):
                cell[key] = max(r[key] for r in subset)
            for key in ("recovery_ticks", "shot_values"):
                cell[key] = dict(sum((Counter(r[key]) for r in subset), Counter()))
    return dict(groups=results, runs=runs, exclusions=excluded, builds={k: BUILDS[k] for k in arms},
                targeting=TARGET_HASH, guild=GUILD_HASH, survival=SURVIVAL, recorders=RECORDERS)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--force", action="store_true", help="Audit the separate damage follow-up")
    args = parser.parse_args()
    report = collect(args.folder, force=args.force)
    args.output.write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8")
    print(json.dumps(report["groups"], indent=2))
