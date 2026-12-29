"""Offline audit for 90-second solo Guild openers. No game access required.

Pass the directory with adjacent <tag>.json and <tag>.log captures. Each
cohort is validated independently. The table records target HP changes,
including incidental damage. No conversion to attributed player DPS.
"""
from pathlib import Path
from statistics import median
import argparse
import json
import re

from audit_greatbow_hunts import health, plants, field_actions, projectiles, planted_pose
from greatbow_roster_tactics import NAMES, GUNNERS

# Quest, species code, encounter area, and recorder map (100 denotes night).
QUESTS = {807: ("Rathian", 1, 2, 24), 910: ("Glavenus", 80, 2, 101),
          1002: ("Diablos", 7, 7, 22), 1006: ("Rajang", 23, 7, 22),
          1020: ("Valstrax", 86, 2, 1)}
PRIMARY = (26, 17, 11, 7, 14, 18, 9, 10, 21, 12, 25)
ROSTER = (*PRIMARY, 8, 13, 15, 16, 19, 20)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def validate(d, log, pilot, *, policy="cohort-1"):
    cfg = d["setup"]
    kind, family, level = cfg["gear"]
    quest = d["quest"]
    require(kind in ROSTER and (quest == 807 or kind in PRIMARY), "Unexpected weapon")
    require(quest in QUESTS and (not pilot or quest == 807), "Unexpected quest")
    _, species, area, stage = QUESTS[quest]
    require(d["species"] == species and cfg["quest"] == quest and cfg["area"] == area
            and cfg["stage"] == stage, "Wrong target, map or starting area")
    require(d["style"] == 0 and family == 1 and level == (3 if kind in (25, 26) else 7)
            and d["gear"] == [kind + 32 * (level - 1), family], "Live weapon or style mismatch")
    armor = (446 if pilot else 1066) + int(kind in GUNNERS)
    rank = 3 if pilot else 6
    expected = [[j + 32 * (rank - 1), armor] for j in range(1, 6)]
    require(cfg["armor"] == [armor, rank] and d["live_armor"] == expected
            and d["worn_slots"] == [0, 14, 15, 16, 17, 18, 65535], "Armor or charm mismatch")
    ammo = [208, 50] if kind in (17, 26) else [101, 99] if kind in (11, 13) else [0, 0]
    require(cfg["ammo"] == ammo and cfg["policy"] == ("roster-1" if pilot else policy)
            and cfg["duration"] == 90, "Different supplies, controller or window")
    require(all(s in log for s in ("[gb-link] callbacks=1", "[gb-pivot] attach=1",
                                   f"quest_prep quest {quest} ")), "Missing runtime markers")
    require(not any(s in log for s in ("[dummy] holding", "[dummy] summoned", "[control] emact",
                                       "declined to start", "unrecognized Greatbow")),
            "Invalid runtime or controlled target")
    require(d["end"] == "limit" and d["inputs"], "Incomplete opener")
    rows = d["rows"]
    require(rows and rows[0][8:10] == [area, area] and rows[0][5] == 100
            and rows[0][6] == d["hp"] and 0 <= d["met"] <= .5, "Invalid encounter start")
    require(all(a[0] <= b[0] for a, b in zip(rows, rows[1:])), "Out-of-order observations")
    rows = [r for r in rows if d["met"] - .001 <= r[0] <= d["met"] + 90]
    require(rows and rows[-1][0] - rows[0][0] >= 89 and all(0 < r[6] <= d["hp"] for r in rows),
            "Short window, target lost or implausible HP")
    require(len({tuple(r[18]) for r in rows}) > 1, "No monster motion changes")
    return rows


def move_rate(log):
    """Estimate ticks/s between move markers. This does not measure GPU throughput."""
    pairs = [(int(t), float(s)) for t, s in re.findall(
        r"\[moves\] (\d+) pl \w+ is [\w:]+ \(([\d.]+) s\)", log)]
    if len(pairs) < 2 or pairs[-1][1] - pairs[0][1] < 30:
        return None
    return round((pairs[-1][0] - pairs[0][0]) / (pairs[-1][1] - pairs[0][1]), 2)


def inspect(d, log, pilot):
    rows = validate(d, log, pilot)
    kind = d["setup"]["gear"][0]
    h = health(rows)
    intervals = list(zip(rows, rows[1:]))
    h.update(move_ticks_s=move_rate(log), weapon=NAMES[kind], quest=d["quest"], target=QUESTS[d["quest"]][0],
             attack=d["attack"][0], affinity=d["attack"][1],
             net=h["damage"] - h["recovery"],
             progress_pct=round(100 * (h["damage"] - h["recovery"]) / h["hp_start"], 3),
             largest_gap_s=round(max(b[0] - a[0] for a, b in intervals), 3),
             actions=sum(a[1] != b[1] and b[1][0] == 16 for a, b in intervals),
             reacting_s=round(sum(b[0] - a[0] for a, b in intervals
                                  if a[1][0] in (64, 128) and a[5]), 2),
             first_half_loss=sum(max(0, a[6] - b[6]) for a, b in intervals
                                 if b[0] <= d["met"] + 45))
    if kind == 12:
        # Custom Magnet Spike actions can bypass the standard action table.
        h["custom_move_markers"] = [int(x) for x in re.findall(r"msport: action (\d+) \(", log)]
    if kind in (26, 17, 11):
        h["shots"] = projectiles(log, kind, d["actor"])
        h["ammo"] = field_actions(rows, kind)
    if kind == 26:
        h["draw"] = plants(rows)
        h["poses"] = planted_pose(log)
    return h


def check_grid(results, pilot, *, uncoated=False, expanded=False):
    kinds = (26, 17) if uncoated else ROSTER if pilot else PRIMARY
    expected = {(q, NAMES[k]) for k in kinds for q in ([807] if pilot else QUESTS)}
    if expanded:
        expected.update((807, NAMES[k]) for k in ROSTER)
    cells = [(r["quest"], r["weapon"]) for r in results]
    require(len(set(cells)) == len(cells), "Duplicate weapon and quest")
    require(set(cells) == expected, f"Missing or unexpected cells {sorted(expected ^ set(cells))}")


def summarize(results):
    check_grid(results, False)
    totals = []
    for k in PRIMARY:
        group = [r for r in results if r["weapon"] == NAMES[k]]
        values = [r["progress_pct"] for r in group]
        totals.append(dict(weapon=NAMES[k], net=sum(r["net"] for r in group),
                           loss=sum(r["damage"] for r in group),
                           recovery=sum(r["recovery"] for r in group),
                           median_progress_pct=median(values), positive=sum(v > 0 for v in values),
                           hunter_lost=sum(r["hunter_lost"] for r in group),
                           faints=sum(r["faints"] for r in group)))
    comparisons = []
    for q, (name, *_) in QUESTS.items():
        group = [r for r in results if r["quest"] == q]
        great = next(r for r in group if r["weapon"] == NAMES[26])
        others = [r for r in group if r is not great]
        stock = [r for r in others if r["weapon"] not in (NAMES[12], NAMES[25])]
        comparisons.append(dict(target=name,
                                stock_pct=round(median(r["progress_pct"] for r in stock), 3),
                                stock_net=median(r["net"] for r in stock),
                                stock_first_half=median(r["first_half_loss"] for r in stock),
                                greatbow_pct=great["progress_pct"],
                                peers_pct=round(median(r["progress_pct"] for r in others), 3),
                                peers_net=median(r["net"] for r in others),
                                peers_loss=median(r["damage"] for r in others),
                                peers_hunter_lost=median(r["hunter_lost"] for r in others)))
    return totals, comparisons


def verify_coating_policy(d, uncoated):
    require(bool(d.get("skip_coating")) == uncoated, "Coating policy mismatch")
    if uncoated:
        require(all(r[21][0] == 74 for r in d["rows"]), "Unexpected coating")
        require(not any("A 9 1" in cmd or "A 9 50" in cmd for cmd in d["inputs"]),
                "Attempted to apply coating")


def collect(files, pilot, *, uncoated=False):
    results = []
    controllers = set()
    melee = set()
    for path in sorted(files):
        try:
            d = json.loads(path.read_text(encoding="utf-8"))
            controllers.add(d["controller_sha256"])
            if d["setup"]["gear"][0] not in GUNNERS:
                melee.add(d["melee_sha256"])
            verify_coating_policy(d, uncoated)
            results.append(inspect(d, path.with_suffix(".log").read_text(errors="replace"), pilot))
        except (ValueError, KeyError, IndexError, OSError) as e:
            raise ValueError(f"{path.name} - {e}") from e
    check_grid(results, pilot, uncoated=uncoated, expanded=not pilot and not uncoated)
    require(len(controllers) == 1 and len(melee) == int(not uncoated), "Controller changed within cohort")
    order = {NAMES[k]: i for i, k in enumerate(ROSTER)}
    results.sort(key=lambda r: (order[r["weapon"]], r["quest"]))
    return dict(ranged_sha256=controllers.pop(), melee_sha256=melee.pop() if melee else None, runs=results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    pilot = collect(args.directory.glob("*_R1-*-*.json"), True)
    main = collect(args.directory.glob("*_P1-*-*.json"), False)
    bare = collect(args.directory.glob("*_N1-*-*.json"), False, uncoated=True)
    require(main["ranged_sha256"] == bare["ranged_sha256"], "Ranged controller changed")
    names = {NAMES[k] for k in PRIMARY}
    main["rathian_only"] = [r for r in main["runs"] if r["weapon"] not in names]
    main["runs"] = [r for r in main["runs"] if r["weapon"] in names]
    totals, comparisons = summarize(main["runs"])
    report = dict(measure="Observed monster HP, including incidental damage. One 90 s opener per cell.",
                  totals=totals, comparisons=comparisons, primary=main, uncoated=bare, diagnostic=pilot)
    encoded = json.dumps(report, indent=2, allow_nan=False) + "\n"
    if args.output:
        args.output.write_text(encoded, encoding="utf-8")
    else:
        print(encoded, end="")
