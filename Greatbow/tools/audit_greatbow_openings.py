"""Compare Diablos opening selection with the six earlier precision controls."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re

from audit_greatbow_diablos import BUILDS, FEEDBACK, interrupted_draws, summarize
from audit_greatbow_handling import measure_guild
from audit_greatbow_roster import require

PILOT = "4e18bea8062e33fbf0815ec6a75a140eaf743dcf16b468fa07b854dee9782648"
CONTROLLER = "1ad5e44c055c22daf6aa9235fdfa23923cf4a683691db48314ce1c4df10fe15c"
RECORDER = "cc192eb370269adff73b9d4589fe55bb368559d531694b8d0192052e7a83a697"


def plants(rows, contacts, events):
    """Join decisions to native plants and launches by draw and shot counters."""
    inputs = {e[0]: e for e in events if e[1] == "recovery input"}
    result = {}
    for a, b in zip(rows, rows[1:]):
        draw, shot = b[4][:2]
        if draw > a[4][0]:
            require(draw == a[4][0] + 1 and draw not in result, "Skipped plant")
            decision = max((t for t in inputs if 0 <= b[0] - t <= 1.2), default=None)
            cue = inputs.pop(decision) if decision is not None else None
            result[draw] = dict(draw=draw, at=b[0], motion=b[18], decision=cue,
                                released=False, hit=False, damage_taken=0)
        if draw not in result:
            continue
        item = result[draw]
        if item["released"]:
            continue
        if a[2] in (1, 2, 3) and draw == a[4][0]:
            item["damage_taken"] += max(0, a[5] - b[5])
        if shot > a[4][1]:
            require(shot == a[4][1] + 1 and shot <= len(contacts), "Unknown release")
            item.update(released=True, hit=bool(contacts[shot-1]))
    require(len(result) == rows[-1][4][0] and
            sum(x["released"] for x in result.values()) == len(contacts), "Missing draw data")
    return list(result.values()), list(inputs.values())


def hp_by_phase(rows):
    """Bucket each same-area HP decrease by the last observed hunter state."""
    losses = Counter()
    for a, b in zip(rows, rows[1:]):
        if not a[5] or not a[8] or a[8] != a[9] or b[5] >= a[5]:
            continue
        if a[2] in (1, 2, 3):
            phase = "committed"
        elif a[2] == 4:
            phase = "recovery"
        else:
            phase = "other"
        losses[phase] += a[5] - b[5]
    return dict(losses)


def inspect(path, revised, *, pilot=False):
    prefix = "Opening" if pilot else "Read" if revised else "Split"
    match = re.fullmatch(r"great_26_3_NewFieldPrecisionCue" + prefix + r"([A-Z])0-1002-1", path.stem)
    require(match, "Unexpected trial name")
    d = json.loads(path.read_text())
    expected = PILOT if pilot else CONTROLLER if revised else None
    require(d.get("openings_hash") == expected, "Unexpected hunter")
    arm = "Pilot" if pilot else "Openings" if revised else "Precision"
    r, rows = measure_guild(path, arm, match[1], 1002, BUILDS["Precision"], FEEDBACK,
                            False, recorder=RECORDER if revised else None)
    return account(r, rows, d["events"])


def account(r, rows, events):
    """Keep plant and interruption accounting identical across controller trials."""
    r["profile"] = "precision"
    r["hp_by_phase"] = hp_by_phase(rows)
    require(sum(r["hp_by_phase"].values()) == r["combat_lost"], "Unassigned combat loss")
    r["plants"], r["unconfirmed_inputs"] = plants(rows, r["contacts_by_release"], events)
    r["events"] = interrupted_draws(rows)
    require(len(r["events"]) == r["draws"]["reaction_interruptions"], "Lost interruption")
    r["stops"] = dict(Counter(e["stop"] for e in r["events"]))
    r["guards"], r["heavy"] = [], []
    return r


def counts(items):
    return dict(plants=len(items), releases=sum(p["released"] for p in items),
                hits=sum(p["hit"] for p in items),
                undamaged_hits=sum(p["hit"] and not p["damage_taken"] for p in items),
                hurt=sum(p["damage_taken"] > 0 for p in items))


def metrics(runs):
    group = summarize(runs)
    items = [p for r in runs for p in r["plants"]]
    group["plants_by_motion"] = {
        str(list(m)): counts([p for p in items if tuple(p["motion"]) == m])
        for m in sorted({tuple(p["motion"]) for p in items})}
    group["all_plants"] = counts(items)
    group["hp_by_phase"] = dict(sum((Counter(r["hp_by_phase"]) for r in runs), Counter()))
    group["decisions_by_attack"] = {
        str(list(m)): counts([p for p in items if p["decision"] and tuple(p["decision"][2]) == m])
        for m in sorted({tuple(p["decision"][2]) for p in items if p["decision"]})}
    group["recovery_inputs_planted"] = counts([p for p in items if p["decision"]])
    group["unconfirmed_inputs"] = sum(len(r["unconfirmed_inputs"]) for r in runs)
    group["hits_per_combat_min"] = round(60 * group["hits"] / group["combat_seconds"], 3)
    return group


def collect(baseline, folder, pilot=None):
    groups, runs, exclusions = {}, [], []
    for root, arm in ((baseline, "Precision"), (pilot, "Pilot"), (folder, "Openings")):
        if root is None:
            continue
        current = []
        selected = set()
        for q, area, tag, kind, stage in json.loads((root/"cohort.json").read_text()):
            if arm == "Precision" and not tag.startswith("NewFieldPrecisionCueSplit"):
                continue
            require((q, area, kind, stage) == (1002, 0, 26, 22), "Wrong hunt")
            path = root / f"great_26_3_{tag}-1002-1.json"
            require(path not in selected, "Duplicate hunter")
            selected.add(path)
            r = inspect(path, arm != "Precision", pilot=arm == "Pilot")
            require(not r["ammo"]["nonpreferred_first_stack"], "Wrong coating")
            current.append(r)
        require(len(current) == 6, "Incomplete cohort")
        groups[arm] = metrics(current)
        runs.extend(current)
        if arm == "Openings":
            for path in sorted(root.glob("great_26_3_*-1.json")):
                if path not in selected:
                    d = json.loads(path.read_text())
                    if d["end"] in ("preparation", "approach") and not d["rows"][-1][4][0]:
                        exclusions.append(dict(tag=path.stem, end=d["end"]))
                    else:
                        other = inspect(path, True)
                        require(other["ammo"]["nonpreferred_first_stack"], "Unexplained exclusion")
                        exclusions.append(dict(tag=path.stem, end=d["end"], ammo=other["ammo"],
                                               net_hp=other["net_hp"]))
    require(all(r["policies"] == runs[0]["policies"] for r in runs), "Different shared policies")
    return dict(build=BUILDS["Precision"], feedback=FEEDBACK, controller=CONTROLLER,
                pilot_controller=PILOT if pilot else None, recorder=RECORDER,
                groups=groups, runs=runs, exclusions=exclusions)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("folder", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--pilot", type=Path)
    args = parser.parse_args()
    report = collect(args.baseline, args.folder, args.pilot)
    args.output.write_bytes((json.dumps(report, indent=2) + "\n").encode())
    print(json.dumps(report["groups"], indent=2))
