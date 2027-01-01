"""Full camp-start Guild comparison on the same 90-tick Greatbow image."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from statistics import median

from audit_greatbow_competitive import pursuit_stall, shared_area
from audit_greatbow_draw import timings
from audit_greatbow_exit import trace
from audit_greatbow_full import outcome_checks
from audit_greatbow_handling import check_handling
from audit_greatbow_high_rank import trial_metrics, validate
from audit_greatbow_precision import contact_counts, release_types
from audit_greatbow_prepared import preparation
from audit_greatbow_release108 import check_renewals
from audit_greatbow_roster import QUESTS, require
from audit_greatbow_strafe90 import FEEDBACK, IMAGE, NAMES, native_checks, rates, strafes
from audit_greatbow_tempo import settled_drift
from greatbow_field90_recorder import CONTROLLER, RECORDER, STRAFE
from greatbow_prepared import loadout
from greatbow_strafe90 import ticks_left

QUEST_IDS = (807, 910, 1006)
KINDS = (26, 17, 11, 9)


def inspect(path, q, kind, repeat, *, recorder=RECORDER, image=IMAGE, feedback=FEEDBACK, armor=False, affinity=80):
    d = json.loads(path.read_text())
    log = path.with_suffix(".log").read_text(errors="replace")
    name, actual, _ = validate(d, log, camp_slots=loadout(kind, 0), expected_build=image, field90=True,
                               expected_affinity=affinity)
    require(d["quest"] == q and actual == kind and d["tag"] == path.stem
            and d["recorder"] == recorder and d["setup"]["feedback"] == feedback,
            "Wrong recorder or participant")
    first = preparation(d)
    rows = d["rows"]
    run = trial_metrics(d, log, name, kind, outcome_checks(d, log))
    run.update(repeat=repeat, met=first[0], together=shared_area(rows),
               longest_pursuit_stall=pursuit_stall(rows),
               combat_lost=sum(max(0, a[5]-b[5]) for a, b in zip(rows, rows[1:])
                               if a[5] and a[8] and a[8] == a[9]),
               policies={**d["policies"], "prepared": d["policy_hash"]})
    if kind != 26:
        return run
    require(d["timed"] and d["field90_hash"] == CONTROLLER and d["strafe90_hash"] == STRAFE
            and (armor or all(not r[32] for r in rows)), "Changed controller or guard")
    require(all(r[3] % 20 in (0,2,4,6,8,10,12,14,16,18,19)
                for r in rows if r[1] == [16, 2] and r[2] == 2), "Changed draw animation")
    contacts, immediate = contact_counts(log.partition("[vk] quest photo requested")[0], d["actor"])
    ammo = run["ammo"]
    require(len(contacts) == ammo["releases"] == rows[-1][4][1]
            and sum(contacts) == ammo["contacts"] + ammo["unmatched"], "Unverified contacts")
    ammo.update(hit_releases=sum(n > 0 for n in contacts), contacts=sum(contacts), unmatched=0)
    shots = trace(rows, contacts, d["events"], [])
    strafes(shots, d)
    for shot in shots:
        move = shot["strafe"]
        if not move or move["lateral"] >= 40:
            continue
        reaction = next((r for r in rows if shot["at"] <= r[0] <= shot["at"]+.65
                         and r[1][0] >= 64), None)
        if reaction:
            move["reaction"] = dict(delay=round(reaction[0]-shot["at"], 3),
                                    action=reaction[1])
    run.update(check_handling(rows, "Power"))
    run.update(release_types(rows, 195))
    require(run["ordinary"]+run["art_samples"] == len(shots), "Missing release values")
    run.update(timing=timings(rows, False), settled_tip=settled_drift(rows),
               renewals=check_renewals(d, clock=ticks_left), launches=shots,
               plants=rows[-1][4][0], immediate=immediate)
    return run


def summarize(runs):
    require(runs and len({r["kind"] for r in runs}) == 1, "Mixed weapons")
    g = rates(runs)
    gross = sum(r["health"]["damage"] for r in runs)
    regained = sum(r["health"]["recovery"] for r in runs)
    require(gross-regained == g["net_hp"], "Unexplained HP change")
    g.update(gross_hp=gross, recovered_hp=regained,
             gross_per_min=round(60*gross/g["seconds"], 2))
    if runs[0]["ammo"] is not None:
        releases = sum(r["ammo"]["releases"] for r in runs)
        hits = sum(r["ammo"]["hit_releases"] for r in runs)
        g.update(releases=releases, hits=hits,
                 hit_pct=round(100*hits/releases, 1) if releases else None,
                 unmatched=sum(r["ammo"]["unmatched"] for r in runs),
                 nonpreferred=sum(r["ammo"]["nonpreferred_first_stack"] for r in runs))
    if runs[0]["kind"] != 26:
        return g
    shots = [s for r in runs for s in r["launches"]]
    full = [s for s in shots if s["complete"]]
    moves = [s["strafe"] for s in shots if s.get("strafe")]
    g.update(plants=sum(r["plants"] for r in runs),
             precision=sum(r["precision"] for r in runs), ordinary=sum(r["ordinary"] for r in runs),
             shots_per_min=round(len(shots)*60/g["seconds"], 3),
             observed_pulls=sum(r["observed_pulls"] for r in runs),
             max_root=max(r["max_root_drift"] for r in runs), max_tip=max(r["max_tip_drift"] for r in runs),
             settled_tip=max(r["settled_tip"] for r in runs),
             post_shot=dict(samples=len(full), hurt=sum(s["lost"] > 0 for s in full),
                            heavy=sum(s["heavy"] for s in full), lost=sum(s["lost"] for s in full),
                            mean_loss=round(sum(s["lost"] for s in full)/len(full), 2) if full else None))
    moved = [s for s in full if s["strafe"] and s["strafe"]["lateral"] >= 40]
    g["post_shot"].update(confirmed=len(moved), hurt_after_confirmed=sum(s["lost"] > 0 for s in moved))
    for field in ("ready", "launched"):
        times = [t for r in runs for t in r["timing"][field]]
        g[field] = dict(n=len(times), median=round(median(times), 4) if times else None)
    for side in ("left", "right"):
        group = [s for s in moves if s["side"] == side]
        g[side] = dict(requests=len(group), confirmed=sum(s["lateral"] >= 40 for s in group),
                       median=round(median(s["lateral"] for s in group), 1) if group else None,
                       reversed=sum(s["opposite"] >= 40 for s in group))
    return g


def collect(folder, build, previous):
    for name, digest in (("field90", CONTROLLER), ("strafe90", STRAFE)):
        require(sha256(Path(__file__).with_name(f"greatbow_{name}.py").read_bytes()).hexdigest()
                == digest, "Changed test hunter")
    fixtures = native_checks(previous, build/"strafe90"/"validation.json")
    runs, used = [], set()
    for q, area, tag, kind, stage in json.loads((folder/"cohort.json").read_text()):
        require(q in QUEST_IDS and kind in KINDS and area == 0 and stage == QUESTS[q][3]
                and tag.endswith("0"), "Unexpected hunt")
        filename = f"{NAMES[kind]}_{kind}_{3 if kind == 26 else 7}_{tag}-{q}-1.json"
        require(filename not in used, "Duplicate participant")
        used.add(filename)
        runs.append(inspect(folder/filename, q, kind, tag[-2]))
    require(Counter((r["quest"], r["kind"]) for r in runs) ==
            Counter({(q, k): 2 for q in QUEST_IDS for k in KINDS}), "Incomplete roster")
    require(all(r["policies"] == runs[0]["policies"] for r in runs), "Changed shared tactics")
    excluded, pilots = [], []
    for p in sorted(folder.glob("*-1.json")):
        if p.name not in used:
            d = json.loads(p.read_text())
            if p.stem == "great_26_3_NewFieldStrafe90CueA0-910-1":
                pilot = inspect(p, 910, 26, "A")
                require(pilot["met"] > 180 and pilot["longest_pursuit_stall"] >= 90,
                        "Unexpected camp pilot")
                pilots.append(pilot)
                continue
            require(d["end"] in ("preparation", "approach", "zone") and "met" not in d
                    and not d["rows"][-1][4][0], "Unaccounted hunt")
            excluded.append(dict(tag=p.stem, end=d["end"]))
    require(all(r["longest_pursuit_stall"] < 90 for r in runs), "Prolonged navigation failure")
    groups = {}
    for q in (*QUEST_IDS, None):
        table = {}
        for k in KINDS:
            group = [r for r in runs if r["kind"] == k and (q is None or q == r["quest"])]
            table[group[0]["weapon"]] = summarize(group)
        groups[QUESTS[q][0] if q else "Combined"] = table
    return dict(build=IMAGE, feedback=FEEDBACK, controller=CONTROLLER, recorder=RECORDER,
                groups=groups, runs=runs, exclusions=excluded, route_pilots=pilots, native_contacts=fixtures)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("folder", "build", "previous_validation", "output"):
        parser.add_argument(field, type=Path)
    args = parser.parse_args()
    report = collect(args.folder, args.build, args.previous_validation)
    args.output.write_bytes((json.dumps(report, indent=2)+"\n").encode())
    print(json.dumps(report["groups"], indent=2))
