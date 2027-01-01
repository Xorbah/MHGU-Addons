"""Validate the 90-tick strafe trial, prior Guild hunts and same-build peers."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from math import cos, sin, tau
from pathlib import Path
from statistics import median

from audit_greatbow_competitive import shared_area
from audit_greatbow_draw import timings
from audit_greatbow_evade108 import check_defenses, inspect as baseline
from audit_greatbow_exit import account_exit
from audit_greatbow_full import outcome_checks
from audit_greatbow_handling import measure_guild
from audit_greatbow_high_rank import trial_metrics, validate
from audit_greatbow_openings import account
from audit_greatbow_power import label_releases, other_targets
from audit_greatbow_prepared import preparation
from audit_greatbow_range import DRAW108
from audit_greatbow_release108 import annotate, check_renewals
from audit_greatbow_roster import require
from audit_greatbow_tempo import settled_drift
from greatbow_diablos import RUSHES
from greatbow_prepared import loadout
from greatbow_strafe90 import ticks_left
from greatbow_strafe90_recorder import CONTROLLER, EVADE, RECORDER

IMAGE = "1e5e2aadc939b6dc4ce7b4da84fd8a2720b454153b5f6f84fc85fcc249d5f328"
FEEDBACK = "f790b177b5b91b4caf9a9b488c5bba526095113583bf1cb95f8b32d4f4c75ee2"
NAMES = {26: "great", 17: "bow", 11: "hbg", 9: "hammer"}


def native_checks(control, trial):
    fixtures = []
    for path, image, ticks in ((control, DRAW108, 108), (trial, IMAGE, 90)):
        report = json.loads(path.read_text())
        require(report["status"] == "passed" and report["native_instructions_executed"]
                and report["nso_sha256"] == image, "Unverified image")
        slides = report["slides"]
        require(len(slides) == len({s["main_slide"] for s in slides}) == 2, "Missing relocation")
        for slide in slides:
            cases = [t for t in report["tests"] if t.startswith(slide["main_slide"][2:]+":")]
            require(any(f"{ticks}-tick lock" in t for t in cases), "Lock not tested")
            if ticks == 90:
                require(any("post-launch strafe, both sides" in t for t in cases), "Missing strafe")
            fixtures.append(slide["greatbow_contacts"])
    require(len(fixtures[0]) == 24 and all(f == fixtures[0] for f in fixtures),
            "Changed native damage")
    return fixtures[0]


def strafes(shots, data):
    """Measure motion on the firing axis before any roll, hit reaction or free movement."""
    sent = Counter((t, tuple(cmd)) for t, *cmd in data["inputs"])
    sides = {}
    for t, n, tick, side, cmd in data["strafes"]:
        require(1 <= n <= len(shots) and 1 <= tick <= 14 and side in (-1, 1)
                and side == sides.setdefault(n, side), "Invalid strafe direction or timing")
        require(-.12 <= t-shots[n-1]["at"] <= .65 and
                cmd == ("STICK_LEFT 9" if side == 1 else "STICK_RIGHT 9")
                and sent[t, (cmd,)] > 0, "Unmatched lateral input")
        sent[t, (cmd,)] -= 1
    for shot in shots:
        n = shot["shot"]
        shot["strafe"] = None
        if n not in sides:
            continue
        frames = []
        pending = None
        for row in data["rows"]:
            if row[0] < shot["at"]:
                continue
            # Action and counter are read separately. The launch counter can
            # advance before the draw action changes, even at recovery tick 0.
            # Only bridge that first row to
            # the same draw's immediate firing pose, never across a reaction.
            if (pending is None and not frames and row[0] == shot["at"] and
                    row[4][1] == n and row[1] == [16, 2] and
                    (row[2] == 3 or (row[2] == 4 and row[3] == 0))):
                pending = row
                continue
            if pending is not None:
                require(row[0]-pending[0] <= .10 and row[4][:2] == pending[4][:2]
                        and row[1] in ([16, 0], [16, 1]) and row[2] == 4 and row[3] <= 3,
                        "Unresolved release transition")
                pending = None
            if row[4][1] != n or row[2] != 4 or row[3] > 20 or row[1] not in ([16, 0], [16, 1]):
                break
            frames.append(row)
        require(frames, "Missing release pose")
        first = frames[0]
        angle = first[22]*tau/65536
        x, _, z = first[10][:3]
        drift = [sides[n]*((r[10][0]-x)*cos(angle)-(r[10][2]-z)*sin(angle)) for r in frames]
        shot["strafe"] = dict(side="left" if sides[n] == 1 else "right",
                              first_tick=first[3], last_tick=frames[-1][3],
                              lateral=round(max(drift), 1), opposite=round(-min(drift), 1))


def inspect(path, kind, repeat):
    data = json.loads(path.read_text())
    log = path.with_suffix(".log").read_text(errors="replace")
    require(data["tag"] == path.stem and data["style"] == 0 and data["quest"] == 1002
            and data["recorder"] == RECORDER and data["setup"]["feedback"] == FEEDBACK
            and data["setup"]["gear"][0] == kind, "Wrong participant")
    if kind != 26:
        name, _, _ = validate(data, log, camp_slots=loadout(kind, 0), expected_build=IMAGE)
        preparation(data)
        r = trial_metrics(data, log, name, kind, outcome_checks(data, log))
        r["together"] = shared_area(data["rows"])
        r["combat_lost"] = sum(max(0, a[5]-b[5]) for a, b in zip(data["rows"], data["rows"][1:])
                               if a[5] and a[8] and a[8] == a[9])
        r["repeat"] = repeat
        return r
    require(data["strafe90_hash"] == CONTROLLER and data["evade108_hash"] == EVADE,
            "Wrong strafe controller")
    r, rows = measure_guild(path, "Power", repeat, 1002, IMAGE, FEEDBACK, True, recorder=RECORDER)
    account(r, rows, data["events"])
    account_exit(r, data, path)
    r.update(arm="Strafe90", profile="strafe90", timing=timings(rows, False),
             after_tick_zero=settled_drift(rows), renewals=check_renewals(data, clock=ticks_left))
    require(all(b[3] % 20 in (0,2,4,6,8,10,12,14,16,18,19)
                for b in rows if b[2] == 2 and b[1] == [16, 2]), "Unexpected pull timeline")
    label_releases(r, rows, True, other_targets(log.partition("[vk] quest photo requested")[0],
                                               data["actor"]))
    annotate(r, rows)
    check_defenses(r["exit_samples"], data)
    strafes(r["exit_samples"], data)
    return r


def rates(runs):
    seconds = sum(r["health"]["seconds"] for r in runs)
    area = sum(r["together"]["seconds"] for r in runs)
    hp = sum(r["net_hp"] for r in runs)
    active = sum(r["together"]["net"] for r in runs)
    return dict(hunts=len(runs), clears=sum(r["health"]["hp_end"] == 0 for r in runs),
                faints=sum(r["health"]["faints"] for r in runs), seconds=round(seconds, 3),
                area_seconds=round(area, 3), net_hp=hp, net_per_min=round(hp*60/seconds, 2),
                net_per_area_min=round(active*60/area, 2),
                hunter_loss_per_area_min=round(60*sum(r["combat_lost"] for r in runs)/area, 2),
                median_net_rate=round(median(r["net_hp"]*60/r["health"]["seconds"] for r in runs), 2))


def greatbow(runs):
    result = rates(runs)
    shots = [s for r in runs for s in r["exit_samples"]]
    complete = [s for s in shots if s["complete"]]
    rush = [s for s in complete if tuple(s["motion"]) in RUSHES]
    hp = sum(s["hp_drop"] or 0 for s in shots)
    ordinary = sum(r["ordinary"] for r in runs)
    precise = sum(r["precision"] for r in runs)
    result.update(plants=sum(len(r["plants"]) for r in runs), releases=len(shots),
                  hits=sum(s["hit"] for s in shots), hit_pct=round(100*sum(s["hit"] for s in shots)/len(shots), 1),
                  ordinary=ordinary, precision=precise, precision_pct=round(100*precise/ordinary, 1),
                  direct=hp, direct_per_min=round(hp*60/result["seconds"], 2),
                  direct_per_area_min=round(hp*60/result["area_seconds"], 2),
                  shots_per_min=round(len(shots)*60/result["seconds"], 3),
                  observed_pulls=sum(r["observed_pulls"] for r in runs),
                  max_root=max(r["max_root_drift"] for r in runs),
                  max_tip=max(r["max_tip_drift"] for r in runs),
                  settled_tip=max(r["after_tick_zero"] for r in runs),
                  post_shot=dict(samples=len(complete), heavy=sum(s["heavy"] for s in complete),
                                 hurt=sum(s["lost"] > 0 for s in complete),
                                 mean_loss=round(sum(s["lost"] for s in complete)/len(complete), 2),
                                 rushes=len(rush), rush_heavy=sum(s["heavy"] for s in rush)))
    for field in ("ready", "launched"):
        times = [t for r in runs for t in r["timing"][field]]
        result[field] = dict(n=len(times), median=round(median(times), 4))
    for side in ("left", "right"):
        trials = [s["strafe"] for s in shots if s.get("strafe") and s["strafe"]["side"] == side]
        if trials:
            result[side] = dict(inputs=len(trials), moved=sum(s["lateral"] >= 40 for s in trials),
                                median=median(s["lateral"] for s in trials),
                                reversed=sum(s["opposite"] >= 40 for s in trials))
    return result


def collect(base, folder, control_validation, roster):
    require(sha256(Path(__file__).with_name("greatbow_strafe90.py").read_bytes()).hexdigest()
            == CONTROLLER, "Controller drift")
    contacts = native_checks(control_validation, folder/"strafe90"/"validation.json")
    comparison = []
    for quest, area, tag, kind, stage in json.loads((base/"cohort.json").read_text()):
        require((quest, area, kind, stage) == (1002, 0, 26, 22), "Unexpected baseline")
        comparison.append(baseline(base/f"great_26_3_{tag}-1002-1.json", True))
    require(len({r["tag"] for r in comparison}) == len(comparison) == 6, "Incomplete baseline")
    groups = {"Evade108": greatbow(comparison)}
    runs = []
    for quest, area, tag, kind, stage in json.loads((folder/"cohort.json").read_text()):
        require((quest, area, stage) == (1002, 0, 22) and kind in NAMES, "Unexpected participant")
        path = folder/f"{NAMES[kind]}_{kind}_{3 if kind == 26 else 7}_{tag}-1002-1.json"
        runs.append(inspect(path, kind, tag[-2]))
    require(len({r["tag"] for r in runs}) == len(runs) == 12, "Duplicate or missing hunt")
    require({p.stem for p in folder.glob("*-1002-1.json")} == {r["tag"] for r in runs}, "Extra capture")
    for kind in NAMES:
        selected = [r for r in runs if r["kind"] == kind]
        require(len(selected) == (6 if kind == 26 else 2), "Missing peer")
        if kind == 26:
            require(all(r["policies"] == comparison[0]["policies"] for r in selected+comparison),
                    "Changed shared policies")
            groups["Strafe90"] = greatbow(selected)
        else:
            groups[selected[0]["weapon"]] = rates(selected)
    prior = [r for r in json.loads(roster.read_text())["trials"]
             if r["quest"] == 1002 and r["kind"] != 26 and r["style"] == 0]
    require(len(prior) == len({r["kind"] for r in prior}) == 16, "Incomplete archived roster")
    history = {r["weapon"]: round(60*r["net_hp"]/r["health"]["seconds"], 2) for r in prior}
    return dict(build=IMAGE, feedback=FEEDBACK, controller=CONTROLLER, recorder=RECORDER,
                groups=groups, archived_net_per_min=history, archived_median=median(history.values()),
                native_contacts=contacts, runs=runs, baseline=[r["tag"] for r in comparison])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("baseline", "folder", "control_validation", "roster", "output"):
        parser.add_argument(field, type=Path)
    args = parser.parse_args()
    report = collect(args.baseline, args.folder, args.control_validation, args.roster)
    args.output.write_bytes((json.dumps(report, indent=2)+"\n").encode())
    print(json.dumps(report["groups"], indent=2))
