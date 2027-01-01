"""Compare test hunter survival on three free-moving High Rank quests."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
from statistics import median

from audit_greatbow_competitive import pursuit_stall
from audit_greatbow_guard import IMAGES
from audit_greatbow_high_rank import QUESTS
from audit_greatbow_precision import CONTROLLER, aggregate, measure_trial
from audit_greatbow_roster import require

TARGET_HASH = "e5a52832ec9b9fb4edea7d628ba10bb50515622fb3f5a1946b127b8867eabd9a"
GUILD_HASH = "ed48c62c4118094cf8366c53f177ae4de22ef09463b78bf081c0d49d1d39611f"
SURVIVAL = "8307ec1cb76d9e5576676ba654b39c3d80b86c60505e05273f975c48bfb95d51"
RECORDERS = {"Base": "1c225014de05227eab6ee93f7ad62f1b35ea1c59a183f9b281c971530c36945d",
             "Defense": "64c1568b981b90e7815efb17da869e3b9c79c3ae5fa230fbc653dfa0f7662381"}


def defense_metrics(d, met):
    """Only count a drink with an observed item action and HP gain after the request."""
    rows = d["rows"]
    starts, blocks = rows[-1][14][6:8]
    perfect, extra = rows[-1][19][:2]
    require(0 <= perfect <= starts and 0 <= extra <= perfect and
            perfect + extra <= blocks <= starts + extra, "Invalid Brace counters")
    timings = []
    rolls = clean = 0
    gains = []
    for i, (a, b) in enumerate(zip(rows, rows[1:])):
        if b[19][0] > a[19][0]:
            require(0 <= b[19][2] < 15, "Outside Perfect Brace window")
            timings.append(b[19][2])
        if a[0] < met:
            continue
        if a[5] and b[5] - a[5] >= 20 and [1, 85] in (a[1], b[1]):
            gains.append(b[0])
        if a[1] == [1, 6] or b[1] != [1, 6] or not b[8] or b[8] != b[9]:
            continue
        # A damage-free interval is a proxy. It cannot establish that a hit was avoided.
        j = i + 1
        while j + 1 < len(rows) and rows[j][0] < b[0] + .75:
            j += 1
        if rows[j][0] >= b[0] + .75:
            rolls += 1
            clean += all(rows[k][5] >= rows[k-1][5] for k in range(i+1, j+1))
    pending = None
    attempts = restored = 0
    for t, event, value in d["heals"]:
        if event == "drink":
            pending = t
            attempts += 1
        elif pending is not None:
            if event == "restored" and value >= 20 and any(
                    pending - .01 <= g <= pending + 5.1 and abs(t-g) < .3 for g in gains):
                restored += 1
            pending = None
    return dict(braces=starts, blocks=blocks, perfects=perfect, extra_blocks=extra,
                perfect_frames=timings, attempts=attempts, restored=restored,
                rolls=rolls, clean_rolls=clean, calls=dict(Counter(
                    e[1] for e in d.get("defense", []))))


def inspect(path):
    match = re.fullmatch(r"great_26_3_NewFieldPrecisionCue(Base|Defense)([A-Z])0-(807|1002|1006)-1",
                         path.stem)
    require(match, "Unknown survival trial")
    arm, rep, q = match.groups()
    d = json.loads(path.read_text())
    log = path.with_suffix(".log").read_text(errors="replace")
    require(d["tag"] == path.stem and d["quest"] == int(q) and d["style"] == 0 and
            d["timed"] and d["setup"]["gear"] == [26, 1, 3], "Wrong participant")
    require(d["precision_hash"] == CONTROLLER and d["guild_hash"] == GUILD_HASH and
            d.get("target_hash") == (TARGET_HASH if int(q) == 1006 else None) and
            d.get("survival_hash") == (SURVIVAL if arm == "Defense" else None),
            "Unexpected Guild policy")
    r = measure_trial(d, log, arm, rep, "precision", 26, True, RECORDERS[arm])
    require(not r["ammo"]["nonpreferred_first_stack"], "Wrong coating")
    r.update(defense_metrics(d, r["met"]))
    rows = d["rows"]
    # Match the shared_area() denominator, including the hit that caused a faint.
    r["combat_lost"] = sum(max(0, a[5] - b[5]) for a, b in zip(rows, rows[1:])
                           if a[5] and a[8] and a[8] == a[9])
    return r


def rates(group):
    o = aggregate(group)
    for key in ("braces", "blocks", "perfects", "extra_blocks", "attempts", "restored",
                "rolls", "clean_rolls"):
        o[key] = sum(r[key] for r in group)
    combat = sum(r["together"]["seconds"] for r in group)
    lost = sum(r["combat_lost"] for r in group)
    o["combat_loss_per_min"] = round(60 * lost / combat, 1) if combat else None
    o["combat_seconds"] = round(combat, 3)
    o["median_combat_s"] = round(median(r["together"]["seconds"] for r in group), 1)
    o["perfect_frames"] = [t for r in group for t in r["perfect_frames"]]
    o["median_per_hunt_net_rate"] = round(median(
        60*r["net_hp"]/r["health"]["seconds"] for r in group), 1)
    return o


def collect(folder):
    arms, quests = ("Base", "Defense"), QUESTS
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
        require(stall >= 90 or d["end"] in ("preparation", "approach", "zone", "unload", "error"),
                "Unexplained exclusion")
        excluded.append(dict(tag=path.stem, end=d["end"], stall=stall))
    results = {QUESTS[q][0] if q else "all": {
        arm: rates([r for r in runs if (not q or r["quest"] == q) and r["arm"] == arm])
        for arm in arms} for q in (*quests, None)}
    return dict(groups=results, runs=runs, exclusions=excluded, build=IMAGES["precision"],
                targeting=TARGET_HASH, guild=GUILD_HASH, survival=SURVIVAL, recorders=RECORDERS)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    report = collect(args.folder)
    args.output.write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8")
    print(json.dumps(report["groups"], indent=2))
