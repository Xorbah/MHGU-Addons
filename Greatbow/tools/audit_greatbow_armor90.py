"""Audit the final-second armor trial against the six archived 90-tick field hunts."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from audit_greatbow_field90 import QUEST_IDS, inspect, summarize
from audit_greatbow_roster import QUESTS, require
from audit_greatbow_strafe90 import IMAGE as CONTROL
from greatbow_field90_recorder import RECORDER

IMAGE = "cb107fe98de5ad05225f744dd04089deced933e5bec5365e527f8b3a55031a6d"
FEEDBACK = "a88fe86701ae5175e0b6bbe32179cb89e99588b9461e93697100918b9985a5ad"


def native_checks(path, previous):
    report = json.loads(path.read_text())
    require(report["status"] == "passed" and report["native_instructions_executed"]
            and report["nso_sha256"] == IMAGE and previous["build"] == CONTROL,
            "Unexpected native image")
    require(len(report["slides"]) == len({s["main_slide"] for s in report["slides"]}) == 2,
            "Missing relocation")
    for slide in report["slides"]:
        checks = [t for t in report["tests"] if t.startswith(slide["main_slide"][2:]+":")]
        for case in ("last 30 ticks of draw armor", "90-tick lock", "post-launch strafe, both sides"):
            require(any(case in t for t in checks), "Missing check for "+case)
        require(len(slide["greatbow_contacts"]) == 24 and
                slide["greatbow_contacts"] == previous["native_contacts"], "Damage changed")


def armor_events(rows, launches):
    # In solo Guild the vault counter is otherwise unused. It increments per
    # suppressed reaction, not per damage event. Join to launches by plant ID.
    fired = {s["draw"]: s for s in launches}
    events = []
    require(rows[0][32] == 0, "Nonzero starting armor counter")
    for a, b in zip(rows, rows[1:]):
        count = b[32]-a[32]
        if not count:
            continue
        draw = b[4][0]
        require(count > 0 and draw and a[4][0] == draw and b[0]-a[0] < .35,
                "Invalid armor counter interval")
        # The counter may advance between pose samples on the first or last tick.
        require((a[2] == 2 and a[3] >= 66) or (b[2] == 2 and b[3] >= 66),
                "Reaction outside final second")
        shot = fired.get(draw)
        if shot:
            require(shot["at"] >= a[0], "Launch predates protection")
        near = [r for r in rows if a[0]-.15 <= r[0] <= b[0]+.15 and r[4][0] == draw]
        events.append(dict(draw=draw, at=b[0], count=count, before=a[2:4], after=b[2:4],
                           hp_before=a[5], hp_after=b[5],
                           to_launch=round(shot["at"]-b[0], 3) if shot else None,
                           hp_loss_nearby=sum(max(0, u[5]-v[5]) for u,v in zip(near, near[1:])),
                           fired=bool(shot), hit=bool(shot and shot["hit"])))
    return events


def trial(folder, q, repeat):
    path = folder/f"great_26_3_NewFieldArmor90Cue{repeat}0-{q}-1.json"
    run = inspect(path, q, 26, repeat, image=IMAGE, feedback=FEEDBACK, armor=True)
    require(run["max_root_drift"] == 0 and run["settled_tip"] <= .1, "Draw lock changed")
    require(run["longest_pursuit_stall"] < 90, "Prolonged navigation failure")
    rows = json.loads(path.read_text())["rows"]
    run["armor"] = armor_events(rows, run["launches"])
    fired = {s["draw"] for s in run["launches"]}
    run["interruptions"] = [
        dict(draw=a[4][0], phase=a[2], marker=a[3], reaction=b[1], gap=round(b[0]-a[0], 3))
        for a,b in zip(rows, rows[1:]) if a[2] in (1, 2, 3) and b[2] not in (1, 2, 3, 4)
        and a[4][0] not in fired and b[4][1] == a[4][1]]
    run["max_draw_gap"] = round(max((b[0]-a[0] for a,b in zip(rows, rows[1:])
                                     if a[2] in (1, 2, 3)), default=0), 3)
    return run


def group(runs):
    g = summarize(runs)
    events = [e for r in runs for e in r.get("armor", [])]
    g.update(interrupted=g["plants"]-g["releases"],
             completion_pct=round(100*g["releases"]/g["plants"], 1) if g["plants"] else None,
             resisted=sum(e["count"] for e in events))
    for name, key in (("protected", None), ("protected_fired", "fired"), ("protected_hit", "hit")):
        g[name] = sum(len({e["draw"] for e in r.get("armor", []) if not key or e[key]}) for r in runs)
    return g


def partial_run(path):
    """Keep the first Rathian attempt visible without inferring missing poses."""
    data = json.loads(path.read_text())
    rows = data["rows"]
    require(data["setup"]["build"] == IMAGE and data["recorder"] == RECORDER
            and data["setup"]["feedback"] == FEEDBACK and data["quest"] == 807
            and data["end"] == "third_faint", "Wrong partial record")
    fired = rows[-1][4][1]
    observed = {r[4][1] for r in rows if r[2] == 4 and r[31]}
    missing = sorted(set(range(1, fired+1))-observed)
    require(missing, "No missing release poses")
    return dict(tag=data["tag"], outcome=data["end"], missing_releases=missing,
                max_gap=round(max(b[0]-a[0] for a,b in zip(rows, rows[1:])), 3),
                plants=rows[-1][4][0], releases=fired, resisted=rows[-1][32],
                net_hp=rows[0][6]-rows[-1][6])


def collect(folder, previous):
    old = json.loads(previous.read_text())
    native_checks(folder/"armor90"/"validation.json", old)
    require(sha256((folder/"field90.py").read_bytes()).hexdigest() == old["recorder"] == RECORDER,
            "Recording policy changed")
    before = [r for r in old["runs"] if r["kind"] == 26]
    partial = partial_run(folder/"great_26_3_NewFieldArmor90CueA0-807-1.json")
    runs = [trial(folder, q, rep) for q in QUEST_IDS for rep in ("BC" if q == 807 else "AB")]
    require(Counter(r["quest"] for r in runs) == Counter(r["quest"] for r in before)
            and {p.stem for p in folder.glob("*-1.json")} == {r["tag"] for r in runs} | {partial["tag"]},
            "Unaccounted hunt")
    for r in runs:
        prior = next(p for p in before if p["quest"] == r["quest"])
        require(all(r[k] == prior[k] for k in ("attack", "slots", "controller", "policies", "style")),
                "Hunter configuration changed")
    groups = {}
    for q in (*QUEST_IDS, None):
        groups[QUESTS[q][0] if q else "Combined"] = {
            name: group([r for r in data if not q or r["quest"] == q])
            for name, data in (("before", before), ("armor", runs))}
    return dict(build=IMAGE, feedback=FEEDBACK, control=CONTROL, recorder=RECORDER,
                native_contacts=old["native_contacts"], groups=groups, runs=runs, partial=partial)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("folder", "previous", "output"):
        parser.add_argument(field, type=Path)
    args = parser.parse_args()
    result = collect(args.folder, args.previous)
    args.output.write_bytes((json.dumps(result, indent=2)+"\n").encode())
    print(json.dumps(result["groups"]["Combined"], indent=2))
