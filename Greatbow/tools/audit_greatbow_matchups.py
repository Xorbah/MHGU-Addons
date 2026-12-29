"""Compare archived deliberate shots with the matchup controller on the same combat build.

Usage: python tools/audit_greatbow_matchups.py punish matchups --output report.json
Both directories contain paired field-recorder JSON and native log files.
"""
import argparse
import json
from math import hypot, pi, sin, atan2
from pathlib import Path
from statistics import median

from audit_greatbow_punish import BUILDS, QUESTS, WAIT, check_grid, read_run, require, totals

# The second revision only added a shorter Maccao approach, disabled by
# default. One Glavenus run loaded it while the game was starting.
ORIGINAL = "77c8301649f02a1984d0a3cd5b519630557c6ee26afd97aaff24c5820b284037"
WITH_RANGE = "d8a2fad51e884e47c664712295a07b28e1f2d6352f7382ff6b71a76350b38421"

# Explicitly permit the new cues only when reading the matchup controller.
CUES = {(807, (2, 9)): ("approach", .15, 1.85), (807, (1, 0)): ("roar", .12, 1.3),
        (1020, (2, 12)): ("turn", .2, 1.1)}
HUNTS = ("NewHunt1", "NewHunt2", "NewHunt3")
CLOSE = ("NewClose1", "NewClose2")
EXTRA = ("NewTripCheck1", "NewTripCheck2", "NewTripCheck3")
TRIPS = ("NewTrip1", "NewTrip2", "NewTrip3")


def summarize(runs):
    events = [e for r in runs for e in r["events"]]
    downs = [e for e in events if e["reason"] == "knockdown"]
    durations = [e["release"] - e["plant"] for e in events if e["release"] is not None]
    poses = [p for r in runs for p in r["poses"]]
    return dict(**totals(runs), confirmed_downs=sum(r.get("down_entries", len(r["downs"])) for r in runs),
                down_plants=len(downs), down_releases=sum(e["release"] is not None for e in downs),
                expired_inputs=sum(e["reason"] == "expired knockdown" for e in events),
                releases_during_same_down=sum(e["release"] is not None and e["release"] <= e["down_last_seen"]
                                              for e in downs),
                hits_during_same_down=sum(e["hit_while_down"] for e in downs),
                median_plant_to_release_s=round(median(durations), 3) if durations else None,
                poses=len(poses), max_boot_drift_cm=max((p["boots_cm"] for p in poses), default=None),
                max_tip_drift_cm=max((p["tip_cm"] for p in poses), default=None))


def annotate_distances(path, run):
    """Keep release geometry distinct from distance measured before the R tap."""
    if run["quest"] != 206:
        return
    rows = json.loads(path.read_text(encoding="utf-8"))["rows"]
    for event in run["events"]:
        if event["reason"] != "knockdown" or event["release"] is None:
            continue
        row = next(r for r in rows if r[0] == event["release"])
        x, y, z, mx, my, mz = row[10]
        distance = hypot(mx-x, mz-z)
        error = atan2(mx-x, mz-z) - row[22] * pi / 32768
        event.update(horizontal_distance_at_release_cm=round(distance),
                     hunter_minus_monster_y_cm=y-my,
                     lateral_root_error_cm=round(distance * sin(error), 1))


def inspect(path, group):
    run = read_run(path, group, cues=CUES)
    tight = group in (*CLOSE, *EXTRA)
    require(run["close_range"] == tight, "Wrong approach rule")
    for event in run["events"]:
        quest, reason = run["quest"], event["reason"]
        if quest == 1002:
            require(reason == "after attack" and event["motion_at_input"] == [2, 3]
                    and event["distance_cm"] <= 1080, "Diablos turn rule violated")
        if quest == 206 and reason == "knockdown":
            age = event["input"] - event["since"]
            reach = 1320 if event["height_cm"] <= -65 else (295 if tight else 490)
            require(1.349 <= age <= 5.301 and event["height_cm"] <= 45
                    and event["distance_cm"] <= reach + 130, "Maccao down rule violated")
    return run


def collect(prior, current):
    before = [read_run(p, g) for g in (*WAIT, *TRIPS, "NewTiming")
              for p in sorted(prior.glob(f"great_26_3_{g}-*.json"))]
    before += [read_run(p, g) for g in ("NewReference1", "NewReference2")
               for p in sorted(current.glob(f"great_26_3_{g}-*.json"))]
    after = [inspect(p, g) for g in (*HUNTS, *EXTRA, *CLOSE, "NewTiming", "NewDown", "NewDown2")
             for p in sorted(current.glob(f"great_26_3_{g}-*.json"))]
    check_grid(before, {(g, q) for q in QUESTS for g in WAIT}
               | {(g, 206) for g in (*TRIPS, "NewReference1", "NewReference2")} | {("NewTiming", 807)})
    check_grid(after, {(g, q) for q in QUESTS for g in HUNTS[:2]}
               | {(g, 206) for g in (*HUNTS, *EXTRA, *CLOSE)} | {("NewTiming", 807), ("NewDown", 206), ("NewDown2", 206)})
    for run in before + after:
        if run["quest"] == 206:
            folder = prior if run["group"] in TRIPS else current
            annotate_distances(folder / f"great_26_3_{run['group']}-206-1.json", run)
    tight = [r for r in after if r["close_range"]]
    standard = [r for r in after if not r["close_range"]]
    for run in after:
        expected = WITH_RANGE if run["close_range"] or (run["group"], run["quest"]) == ("NewHunt2", 910) else ORIGINAL
        require(run["matchup_sha256"] == expected, "Unexpected matchup controller revision")
    for key in ("field_sha256", "punish_sha256"):
        require(len({r[key] for r in before+after}) == 1, "Changed base controller")
    data = {}
    for name, runs in (("previous", before), ("matchups", standard)):
        field = [r for r in runs if not r["controlled"] and r["quest"] in QUESTS]
        trips = [r for r in runs if r["group"] in (*TRIPS, *HUNTS) and r["quest"] == 206]
        data[name] = dict(high_rank=summarize(field), great_maccao=summarize(trips),
                          controlled={target: summarize([r for r in runs if r["controlled"]
                                                          and r["target"] == target])
                                      for target in ("Rathian", "Great Maccao")},
                          trials=runs)
    data["close_range"] = dict(great_maccao=summarize([r for r in tight if not r["controlled"]]),
                               controlled=summarize([r for r in tight if r["controlled"]]), trials=tight)
    return dict(build=BUILDS["revised"], **data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prior", type=Path)
    parser.add_argument("current", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    report = collect(args.prior, args.current)
    args.output.write_bytes((json.dumps(report, indent=2, allow_nan=False) + "\n").encode())
