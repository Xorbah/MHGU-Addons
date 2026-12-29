"""Audit full solo hunts recorded by the Greatbow test lab, with no game access.

Run with the local capture directory and --output FILE. Only scheduled cells
with complete outcomes qualify. Never turn an interrupted test into a faint.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
from statistics import median

from audit_greatbow_brace import BUILDS
from audit_greatbow_hunts import health, planted_pose, plants
from audit_greatbow_roster import require
from greatbow_full_hunt import STYLES
from greatbow_roster_tactics import GUNNERS, NAMES

# Village 206. Counts are per hunt, including any time spent pursuing or healing.
CELLS = {(kind, style) for kind in NAMES for style in (range(6) if kind == 26 else (0,))}
STYLE_EVENTS = {
    0: {0: "steady"},
    1: {1: "art_charge", 2: "follow_up", 3: "follow_up_contacts"},
    2: {4: "manual_vault_requests", 5: "air_strikes", 6: "jump_contacts"},
    3: {7: "evade_samples", 8: "counter_shot"},
    4: {12: "brewed", 13: "loaded", 14: "support_activations", 15: "refunds"},
    5: {9: "stance", 10: "primed", 11: "counter_shot"},
}


def validate_setup(d, log, *, expected_build=BUILDS["revised"]):
    cfg = d["setup"]
    kind, family, level = cfg["gear"]
    require((kind, d["style"]) in CELLS and d["style"] == cfg["style"], "Wrong class or style")
    require(cfg["build"] == expected_build and cfg["policy"] == "full-1",
            "Unexpected combat build or policy")
    require(cfg["quest"] == d["quest"] == 206 and d["species"] == 85
            and cfg["area"] == 5 and cfg["stage"] == 1 and cfg["duration"] == 3100,
            "Different quest, species, map or timer")
    require(family == 1 and level == (2 if kind in (25, 26) else 4)
            and d["gear"] == [kind + 32*(level-1), family], "Different live weapon")
    armor = 151 if kind in GUNNERS else 150
    require(cfg["armor"] == [armor, 3] and d["live_armor"] == [[64+j, armor] for j in range(1, 6)]
            and d["worn_slots"] == [0, 14, 15, 16, 17, 18, 65535], "Different armor or charm")
    expected = [208, 50] if kind in (17, 26) else [101, 99] if kind in (11, 13) else [0, 0]
    require(cfg["ammo"] == expected, "Unexpected ammunition")
    if kind == 26:
        require(d["attack"][:2] == [76, 80], "Different Greatbow damage stats")
    require(all(s in log for s in ("[gb-link] callbacks=1", "[gb-pivot] attach=1", "quest_prep quest 206 "))
            and not any(s in log for s in ("[dummy] holding", "[dummy] summoned", "[control] emact",
                                            "[em] emact ", "declined to start", "unrecognized Greatbow")),
            "Controlled target or missing runtime markers")
    if kind == 12:
        require("msport: HUD: Magnet Spike layout" in log and
                re.search(r"msport: state action 16/\d+ step 1 motion 5\d{3} ", log),
                "Missing Magnet Spike animation bank")
    if kind == 25:
        require("body bank verified" in log and "Petrified Tonfa private hit resources active" in log,
                "Missing Tonfa combat resources")
    return kind


def outcome(d, log, *, start_area=5):
    rows = d["rows"]
    require(len(rows) >= 2 and rows[0][8:10] == [start_area, start_area] and rows[0][5:7] == [100, d["hp"]]
            and d["inputs"] and 0 <= d["met"] <= 2, "Missing start of encounter")
    return outcome_checks(d, log)


def outcome_checks(d, log):
    """Check timeline and native outcome after the caller verifies its start conditions."""
    rows = d["rows"]
    require(all(a[0] <= b[0] and 0 < a[6] <= d["hp"] for a, b in zip(rows, rows[1:]))
            and 0 <= rows[-1][6] <= d["hp"], "Invalid timeline")
    h = health(rows)
    # The observer checks target death before incrementing its cart counter.
    # Retain the hunter knockout if both HP values reach zero in the same sample.
    trade = (d["end"] == "target_zero" and rows[-2][5] > 0 and
             rows[-1][5] == rows[-1][6] == 0 and rows[-1][1] == [256, 0])
    require(h["faints"] == d["faints"] + int(trade), "Inconsistent faints")
    h["simultaneous_ko"] = trade
    if d["end"] == "target_zero":
        # Ground and airborne deaths use variants 0 and 1 of the death action.
        require(h["hp_end"] == 0 and rows[-2][6] <= 500 and h["faints"] < 3
                and rows[-2][8] == rows[-2][9] and "[vk] quest photo requested" in log
                and any(int(a, 16) == int(d["actor"], 16)
                        for a in re.findall(r"\[em\] ([\da-fA-F]+) set action 11:[01] ", log)),
                "Clear lacks confirmed target death and quest photo")
    elif d["end"] == "third_faint":
        require(h["faints"] == 3 and h["hp_end"] > 0, "Unconfirmed third faint")
    else:
        raise ValueError("Unresolved hunt, no quest outcome")
    return h


def ranged(kind, rows, log, actor, *, power_slot=0):
    # Native move starts give the denominator even if polling missed a short action.
    # A volley may have multiple contacts. Attribute only hits on the quest actor.
    move = {11: "005", 13: "005", 17: "000", 26: "000"}[kind]
    start = re.compile(r"\[moves\] \d+ pl \w+ is 0010:" + move + " ")
    impact = re.compile(r"\[shotpos\] shell \w+ .*target ([\da-fA-F]+),")
    releases, unmatched = [], 0
    for line in log.splitlines():
        if start.search(line):
            releases.append(0)
        match = impact.search(line)
        if match and int(match[1], 16) == int(actor, 16):
            if releases:
                releases[-1] += 1
            else:
                unmatched += 1
    if kind == 26:
        slots = [b[26][0] for a, b in zip(rows, rows[1:]) if b[26][1] > a[26][1]]
    else:
        actions = {11: (5, 124), 13: (5, 100), 17: (0,)}[kind]

        def firing(r):
            return r[1][0] == 16 and r[1][1] in actions

        slots = [a[21][0] for a, b in zip(rows, rows[1:]) if not firing(a) and firing(b)]
    preferred = 1 if kind in (11, 13) else power_slot
    # Bow may also consume coating on other moves. At depletion GU changes
    # the selected slot to None on the last coated release, before recovery.
    stack = 99 if kind in (11, 13) else 50
    depleted_at = None
    if kind == 17:
        edges = [(a, b) for a, b in zip(rows, rows[1:]) if not firing(a) and firing(b)]
        for n, (a, b) in enumerate(edges, 1):
            if a[21] == [preferred, preferred] and b[21] == [74, preferred] and a[1] == [16, 2]:
                depleted_at = n
                stack = min(stack, n)
                break
    empty_tail = (log.rsplit(" is 0010:005 ", 1)[-1].count(" is 0010:004 ")
                  if kind in (11, 13) else 0)
    return dict(releases=len(releases), empty_tail=empty_tail,
                depleted_at=depleted_at,
                nonpreferred_first_stack=sum(slot != preferred for slot in slots[:stack]),
                hit_releases=sum(bool(n) for n in releases),
                contacts=sum(releases), unmatched=unmatched, sampled_slots=dict(Counter(map(str, slots))),
                preferred_samples=slots.count(preferred),
                sampled_releases=len(slots))


def check_ammo(ammo):
    require(not ammo["releases"] or (ammo["preferred_samples"] and
            not ammo["nonpreferred_first_stack"]), "Wrong ammunition on a sampled launch")
    require(ammo["empty_tail"] <= 3, "Repeated empty trigger after the last shot")


def inspect(path, *, expected_build=BUILDS["revised"]):
    d = json.loads(path.read_text(encoding="utf-8"))
    log = path.with_suffix(".log").read_text(errors="replace")
    require(path.stem == d["tag"], "Wrong recording")
    kind = validate_setup(d, log, expected_build=expected_build)
    h = outcome(d, log)
    rows, style = d["rows"], d["style"]
    combat = log.partition("[vk] quest photo requested")[0]
    result = dict(tag=path.stem, kind=kind, weapon=NAMES[kind], style=STYLES[style],
                  outcome=d["end"], clear_s=h["seconds"] if not h["hp_end"] else None,
                  attack=d["attack"][0], affinity=d["attack"][1], health=h,
                  net_hp=h["hp_start"]-h["hp_end"], recorder=d["recorder"],
                  policy=d["policies"], max_gap_s=round(max(b[0]-a[0] for a, b in zip(rows, rows[1:])), 3))
    h["same_area_s"] = round(h["seconds"] - h["apart_seconds"], 3)
    h["low_hp_same_area_s"] = round(sum(
        b[0] - a[0] for a, b in zip(rows, rows[1:]) if 0 < a[5] < 35 and a[8] == a[9]), 2)
    result["net_hp_per_min"] = round(60 * result["net_hp"] / h["seconds"], 2)
    if kind in GUNNERS:
        result["ammo"] = ranged(kind, rows, combat, d["actor"])
        check_ammo(result["ammo"])
    if kind == 26:
        result["draws"] = plants(rows)
        result["events"] = {name: rows[-1][25][index] for index, name in STYLE_EVENTS[style].items()}
        result["braces"] = rows[-1][14][6]
        result["blocks"] = rows[-1][14][7]
        poses = planted_pose(combat)
        result["pose_count"] = len(poses)
        result["boots_cm"] = max((p["boots_cm"] for p in poses), default=None)
        result["tip_cm"] = max((p["tip_cm"] for p in poses), default=None)
        result["last_motion_samples"] = dict(Counter(
            str(b[27]) for a, b in zip(rows, rows[1:]) if b[26][1] > a[26][1]))
    return result


def aggregate(runs):
    clears = [r["clear_s"] for r in runs if r["clear_s"] is not None]
    return dict(hunts=len(runs), clears=len(clears), clear_times_s=clears,
                median_clear_s=round(median(clears), 2) if clears else None,
                faints=sum(r["health"]["faints"] for r in runs),
                total_time_s=round(sum(r["health"]["seconds"] for r in runs), 2),
                apart_s=round(sum(r["health"].get("apart_seconds", 0) for r in runs), 2),
                net_hp=sum(r["net_hp"] for r in runs),
                hunter_hp_lost=sum(r["health"]["hunter_lost"] for r in runs),
                average_faints=round(sum(r["health"]["faints"] for r in runs) / len(runs), 2),
                pooled_net_hp_per_min=round(60*sum(r["net_hp"] for r in runs) /
                                            sum(r["health"]["seconds"] for r in runs), 1),
                median_net_progress_pct=round(median(100*r["net_hp"]/r["health"]["hp_start"]
                                                     for r in runs), 1),
                median_net_hp_per_min=round(median(60*r["net_hp"]/r["health"]["seconds"]
                                                   for r in runs), 1))


def verify_grid(runs):
    require(len({r["tag"] for r in runs}) == len(runs), "Reused recording")
    require(all(r["policy"] == runs[0]["policy"] for r in runs), "Changed tactics")
    counts = Counter((r["kind"], STYLES.index(r["style"])) for r in runs)
    require(counts == Counter({cell: 2 for cell in CELLS}), "Need two complete runs per cell")


def collect(directory):
    jobs = json.loads((directory / "cohort.json").read_text(encoding="utf-8"))
    runs = []
    for quest, area, group, kind, stage in jobs:
        paths = list(directory.glob(f"*_{kind}_*_{group}-{quest}-1.json"))
        require(len(paths) == 1, f"Missing or duplicate run for {kind}, {group}")
        r = inspect(paths[0])
        require((quest, area, stage, kind, int(group[-1])) ==
                (206, 5, 1, r["kind"], STYLES.index(r["style"])), "Wrong schedule cell")
        runs.append(r)
    verify_grid(runs)
    groups = {}
    for kind, style in sorted(CELLS):
        label = NAMES[kind] + (" " + STYLES[style] if kind == 26 else "")
        groups[label] = aggregate([r for r in runs if r["kind"] == kind and r["style"] == STYLES[style]])
    skip = []
    used = {r["tag"] for r in runs}
    for path in sorted(directory.glob("*-206-1.json")):
        if path.stem not in used:
            other = json.loads(path.read_text(encoding="utf-8"))
            kind = other["setup"]["gear"][0]
            meta = dict(tag=path.stem, end=other["end"], elapsed=other["elapsed"],
                        kind=kind, style=STYLES[other["style"]], hp_start=other["hp"],
                        hp_end=other["rows"][-1][6], faints=other["faints"])
            if kind in GUNNERS:
                log = path.with_suffix(".log").read_text(errors="replace")
                meta["ammo"] = ranged(kind, other["rows"], log, other["actor"])
            skip.append(meta)
    return dict(combat_sha256=BUILDS["revised"], quest=206, groups=groups,
                greatbow=aggregate([r for r in runs if r["kind"] == 26]),
                original_classes=aggregate([r for r in runs if r["kind"] not in (12, 25, 26)]),
                other=aggregate([r for r in runs if r["kind"] != 26]),
                excluded=skip, trials=runs)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("captures", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = collect(args.captures)
    args.output.write_bytes((json.dumps(report, indent=2, allow_nan=False) + "\n").encode())
