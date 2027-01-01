"""Compare progress-timed Guild controllers on three free-moving High Rank quests."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
from statistics import median

from audit_greatbow_competitive import pursuit_stall
from audit_greatbow_guard import IMAGES
from audit_greatbow_high_rank import QUESTS
from audit_greatbow_precision import CONTROLLER, CUE_RECORDER, aggregate, measure_trial
from audit_greatbow_roster import require

TARGET_HASH = "e5a52832ec9b9fb4edea7d628ba10bb50515622fb3f5a1946b127b8867eabd9a"
AIM_HASH = "b89e17a0c98528e55a47d1bce9aa27ae6ef466269cba62983b362cde04228aa5"
RECORDERS = {"Aim": "2f7558ec9408c552e6d0300801d5d61c41038fa34811b5c30eb5f3c7448ed6bf",
             "Base": CUE_RECORDER,
             "Target": "d74fad51a98aa5548411c67ddae8f1149e9b21f31bd5488d99292e986e251a0a"}


def inspect(path):
    match = re.fullmatch(r"great_26_3_NewFieldPrecisionCue(Base|Target|Aim)([A-Z])0-(807|1002|1006)-1",
                         path.stem)
    require(match, "Unknown targeting trial")
    arm, rep, q = match.groups()
    d = json.loads(path.read_text())
    log = path.with_suffix(".log").read_text(errors="replace")
    require(d["tag"] == path.stem and d["quest"] == int(q) and d["style"] == 0 and
            d["timed"] and d["setup"]["gear"] == [26, 1, 3], "Wrong participant")
    require(d["precision_hash"] == CONTROLLER and
            d.get("target_hash") == (TARGET_HASH if arm != "Base" else None) and
            d.get("aim_only_hash") == (AIM_HASH if arm == "Aim" else None),
            "Unexpected aiming policy")
    r = measure_trial(d, log, arm, rep, "precision", 26, True, RECORDERS[arm])
    ammo = r["ammo"]
    require(not ammo["nonpreferred_first_stack"], "Wrong coating")
    r["openings"] = dict(Counter(e[2] for e in d["events"] if e[1] == "target window"))
    return r


def rates(group):
    o = aggregate(group)
    o["accuracy_pct"] = round(100*o["hits"]/o["releases"], 1) if o["releases"] else None
    o["hits_per_min"] = round(60*o["hits"]/o["seconds"], 3)
    o["shots_per_min"] = round(60*o["releases"]/o["seconds"], 3)
    o["immediate"] = sum(r["immediate"] for r in group)
    o["leads"] = sum(r["lead_samples"] for r in group)
    o["openings"] = dict(sum((Counter(r["openings"]) for r in group), Counter()))
    o["median_per_hunt_net_rate"] = round(median(
        60*r["net_hp"]/r["health"]["seconds"] for r in group), 1)
    return o


def series(folder, arms, quests):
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
    return dict(groups=results, runs=runs, exclusions=excluded)


def collect(folder, followup=None):
    report = series(folder, ("Base", "Target"), QUESTS)
    report.update(build=IMAGES["precision"], targeting=TARGET_HASH, recorders=RECORDERS)
    if followup:
        experiment = series(followup, ("Aim",), (807, 1002))
        require(experiment["runs"][0]["policies"] == report["runs"][0]["policies"],
                "Follow-up changed the base controller")
        report.update(aim_only=experiment, aim_controller=AIM_HASH)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--followup", type=Path)
    args = parser.parse_args()
    report = collect(args.folder, args.followup)
    args.output.write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8")
    print(json.dumps(report["groups"], indent=2))
