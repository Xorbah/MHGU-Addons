"""Compare the experimental Diablos range hunter to both earlier cohorts."""
import argparse
import json
from math import hypot
from pathlib import Path
import re
from collections import Counter

from audit_greatbow_diablos import BUILDS, FEEDBACK
from audit_greatbow_exit import OPENINGS, account_exit, region
from audit_greatbow_handling import measure_guild
from audit_greatbow_openings import account
from audit_greatbow_roster import require
from audit_greatbow_sight import collect as previous, summary
from greatbow_exit_recorder import CONTROLLER as EXIT
from greatbow_range_recorder import CONTROLLER, RECORDER, SIGHT


def attach_plans(r, data):
    """Match by native draw number and exact recovery decision time."""
    plans = {p[0]: p for p in data["plans"]}
    require(len(plans) == len(data["plans"]), "Duplicate positioning plan")
    r["range_inputs"] = [e for e in data["events"] if e[1] == "range input"]
    r["plans"] = data["plans"]
    draws = {p["draw"]: p for p in r["plants"]}
    late, moved = {}, Counter()
    require(len(data["forecasts"]) == len(data["aim_log"]), "Lost joint forecast")
    for entry, aim in zip(data["forecasts"], data["aim_log"]):
        draw, tick, bone, lead, at = entry
        require(entry[:3] == aim[:3], "Inconsistent forecast")
        if tick >= 90:
            late[draw] = dict(at=at, tick=tick, target=region(bone), offset=lead)
            if lead:
                require(bone is not None and sum(v*v for v in lead) <= 106**2,
                        "Invalid joint displacement")
                moved[draw] += 1
    for shot in r["exit_samples"]:
        draw = shot["draw"]
        plant = draws[draw]
        decision = plant["decision"]
        plan = plans.get(decision[0]) if decision else None
        if plan:
            require(plan[2] == decision[4] and plan[0] <= plant["at"], "Plan mismatch")
        shot["plant_check"] = (dict(at=plan[0], target=region(plan[4]), original=plan[2],
                                    expected=plan[3], changed_facing=plan[5]) if plan else None)
        shot["late_prediction"] = late.get(draw)
        shot["led_samples"] = moved[draw]
        if draw in late:
            require(plant["at"]-.1 <= late[draw]["at"] <= shot["at"] and
                    late[draw]["target"] == shot["last_aim"], "Wrong forecast draw")


def movement_windows(rows, inputs, plants):
    """Count a plant only if its decision belonged to the same recorded opening."""
    moves = []
    for t, _, motion, distance, expected, step, direction in inputs:
        start = min(rows, key=lambda b: abs(b[0]-t))
        require(abs(start[0]-t) <= .25, "No sample near range input")
        # The normal sampling interval can straddle the start of the plant.
        nearby = [b for b in rows if t <= b[0] <= t+.35 and b[8] == start[8] == b[9]
                  and b[5] and not b[2] and b[4][0] == start[4][0]]
        displacement = None
        if nearby and nearby[-1][0] >= t+.15 and not start[2]:
            displacement = round(hypot(start[10][0]-nearby[-1][10][0],
                                       start[10][2]-nearby[-1][10][2]))
        match = next((p for p in plants if p["decision"] and p["decision"][2] == motion
                      and p["decision"][0]-p["decision"][3] <= t <= p["decision"][0]), None)
        moves.append(dict(at=t, direction=direction, distance=distance, expected=expected,
                          step=step, displacement=displacement, draw=match["draw"] if match else None))
    return moves


POWER = "428048fafe7d1f76b95f6b5660a12db279543da3f913159ee56fc98f38b84284"


POWER_FEEDBACK = "63e19ce5e68a51a760f777219d8479397af7868ebb85b4f74fe43e0a8dd1ca7e"


DRAW108 = "c7d883d6ab3995432d451318e556c579ef139ea0af2a6e040bddef8ab45a3d7d"
DRAW108_FEEDBACK = "de936ece71221414c39f031cb9ecd4022166fb2cb747844911863070a150f2af"


def inspect_range(path, *, power=False, tempo=False, escape=False, shorter=False, release108=False, evade108=False):
    if evade108:
        from greatbow_evade108_recorder import CONTROLLER as EVADE, RECORDER as EVADE_LOOP
        require(release108, "Evasion trial requires calibrated releases")
    if release108:
        from greatbow_release108_recorder import CONTROLLER as RELEASE, RECORDER as RELEASE_LOOP
        require(shorter, "Release calibration requires the 108-tick trial")
    if shorter:
        require(escape, "The shorter draw trial uses the Escape controller")
    if escape:
        from greatbow_escape_recorder import CONTROLLER as ESCAPE, RECORDER as ESCAPE_LOOP
        require(tempo, "Escape requires the tempo controller")
    if tempo:
        from greatbow_tempo_recorder import CONTROLLER as TEMPO, RECORDER as TEMPO_LOOP
        require(power, "Tempo requires the same power build")
    prefix = "Draw108" if shorter else "Power" if power else "Precision"
    trial = "Escape" if escape else "Tempo" if tempo else "Range"
    if release108:
        trial = "Evade108" if evade108 else "Release108"
    match = re.fullmatch(rf"great_26_3_NewField{prefix}Cue{trial}([A-Z])0-1002-1", path.stem)
    d = json.loads(path.read_text())
    if evade108:
        require(d.get("evade108_hash") == EVADE, "Unexpected evasion policy")
    if release108:
        require(d.get("release108_hash") == RELEASE, "Unexpected release policy")
    if escape:
        require(d.get("escape_hash") == ESCAPE, "Unexpected escape policy")
    if tempo:
        require(d.get("tempo_hash") == TEMPO, "Unexpected tempo policy")
    require(match and d["openings_hash"] == OPENINGS and d["exit_hash"] == EXIT and
            d["sight_hash"] == SIGHT and d["range_hash"] == CONTROLLER, "Wrong test hunter")
    r, rows = measure_guild(path, "Power" if power else "Range", match[1], 1002,
                            DRAW108 if shorter else POWER if power else BUILDS["Precision"],
                            DRAW108_FEEDBACK if shorter else POWER_FEEDBACK if power else FEEDBACK,
                            False, recorder=EVADE_LOOP if evade108 else RELEASE_LOOP if release108 else
                            ESCAPE_LOOP if escape else TEMPO_LOOP if tempo else RECORDER)
    if tempo:
        r["arm"] = trial
    account(r, rows, d["events"])
    account_exit(r, d, path)
    attach_plans(r, d)
    r["moves"] = movement_windows(rows, r["range_inputs"], r["plants"])
    return r


def compare_ranges(runs):
    shots = [s for r in runs for s in r["exit_samples"]]
    checked = [s for s in shots if s.get("plant_check")]
    aimed = [s for s in checked if s["plant_check"]["target"] != "center"]
    changes = [(s["plant_check"], s["distance"]) for s in checked
               if "expected" in s["plant_check"] and
               s["plant_check"]["expected"] != s["plant_check"]["original"]]
    result = dict(close=sum(s["distance"] < 420 for s in shots),
                  targeted=sum(s["last_aim"] not in ("center", "untracked") for s in shots))
    if runs[0]["arm"] != "Exit":
        result.update(checked=len(checked), chosen=len(aimed),
                      retained=sum(s["last_aim"] == s["plant_check"]["target"] for s in aimed),
                      missing_late=sum(s["last_aim"] == "untracked" for s in aimed))
    if runs[0]["arm"] in ("Range", "Power", "Tempo", "Escape", "Release108", "Evade108"):
        moves = [m for r in runs for m in r.get("moves", [])]
        following = [s for r in runs for s in r["exit_samples"]
                     if any(m["draw"] == s["draw"] for m in r.get("moves", []))]
        result.update(after_step_shots=len(following), after_step_hits=sum(s["hit"] for s in following),
                      sampled_steps=sum(m["displacement"] is not None for m in moves),
                      moved=sum((m["displacement"] or 0) > 0 for m in moves),
                      same_opening_plants=sum(m["draw"] is not None for m in moves))
        result.update(inputs=dict(Counter(str(e[5]) for r in runs for e in r["range_inputs"])),
                      led_shots=sum(bool(s["led_samples"]) for s in shots),
                      led_hits=sum(bool(s["led_samples"]) and s["hit"] for s in shots),
                      changes=len(changes), better=sum(abs(p["expected"]-d) < abs(p["original"]-d)
                                                       for p, d in changes),
                      facing=sum(s["plant_check"]["changed_facing"] for s in checked))
        for key in ("original", "expected"):
            result[key+"_mae"] = (round(sum(abs(p[key]-d) for p, d in changes)/len(changes), 1)
                                  if changes else None)
    return result


def collect(base, sight, folder):
    prior = previous(base, sight)
    current, excluded = [], []
    for q, area, tag, weapon, stage in json.loads((folder/"cohort.json").read_text()):
        require((q, area, weapon, stage) == (1002, 0, 26, 22), "Unexpected setup")
        run = inspect_range(folder/f"great_26_3_{tag}-1002-1.json")
        require(not run["ammo"]["nonpreferred_first_stack"], "Unexpected coating")
        require(run["policies"] == prior["runs"][0]["policies"], "Changed shared controllers")
        current.append(run)
    names = {r["tag"] for r in current}
    require(len(current) == len(names) == 6, "Incomplete cohort")
    for path in sorted(folder.glob("great_26_3_*-1.json")):
        if path.stem in names:
            continue
        d = json.loads(path.read_text())
        if d["end"] in ("preparation", "approach") and not d["rows"][-1][4][0]:
            excluded.append(dict(tag=path.stem, end=d["end"]))
        else:
            run = inspect_range(path)
            require(run["ammo"]["nonpreferred_first_stack"], "Unexplained exclusion")
            excluded.append(dict(tag=path.stem, end=run["outcome"], ammo=run["ammo"], net_hp=run["net_hp"]))
    groups = dict(prior["groups"], Range=summary(current))
    for name, group in groups.items():
        group["positioning"] = compare_ranges([r for r in prior["runs"]+current if r["arm"] == name])
    return dict(controller=CONTROLLER, recorder=RECORDER, groups=groups, runs=current,
                exclusions=excluded, previous_exclusions=prior["exclusions"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("baseline", "sight", "folder", "output"):
        parser.add_argument(field, type=Path)
    args = parser.parse_args()
    report = collect(args.baseline, args.sight, args.folder)
    args.output.write_bytes((json.dumps(report, indent=2)+"\n").encode())
    print(json.dumps(report["groups"], indent=2))
