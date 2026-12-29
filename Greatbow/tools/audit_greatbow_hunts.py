"""Summarize Greatbow field-controller logs without modifying game files or saves.

Pass one or more completed <tag>.json files with adjacent <tag>.log files.
Use --matched to require all three loadouts and check in-game armor. No zero-HP inference from
missing samples. The time origin is the first shared non-camp area.
"""
import argparse
import json
import re
from math import dist
from pathlib import Path
from statistics import median

WEAPONS = {26: "Greatbow", 17: "Bow", 11: "Heavy Bowgun"}


def changes(rows, index):
    return [a[index] - b[index] for a, b in zip(rows, rows[1:])]


def health(rows):
    target = changes(rows, 6)
    losses = changes(rows, 5)
    seconds = rows[-1][0] - rows[0][0]
    if seconds <= 0:
        raise ValueError("Missing timed combat samples")
    damage = sum(max(0, v) for v in target)
    incoming = sum(max(0, v) for v in losses)
    return dict(seconds=round(seconds, 3), hp_start=rows[0][6], hp_end=rows[-1][6],
                damage=damage, recovery=sum(max(0, -v) for v in target),
                hp_per_minute=round(60 * damage / seconds, 1),
                hunter_lost=incoming, hunter_loss_per_minute=round(60 * incoming / seconds, 1),
                faints=sum(a[5] > 0 == b[5] for a, b in zip(rows, rows[1:])),
                large_heals=sum(a[5] > 0 and b[5] - a[5] >= 15
                                for a, b in zip(rows, rows[1:])),
                apart_seconds=round(sum(b[0] - a[0] for a, b in zip(rows, rows[1:])
                                        if a[8] != a[9]), 2))


def projectiles(log, kind, actor):
    # Native Bow fans and piercing greatarrows may contact a target many times.
    action = "005" if kind == 11 else "000"
    launch = re.compile(r"\[moves\] \d+ pl \w+ is 0010:" + action + " ")
    contact = re.compile(r"\[shotpos\] shell \w+ .*target ([0-9a-fA-F]+),")
    shots = []
    unmatched = 0
    for line in log.splitlines():
        if launch.search(line):
            shots.append(0)
        match = contact.search(line)
        if match and int(match[1], 16) == int(actor, 16):
            if shots:
                shots[-1] += 1
            else:
                unmatched += 1
    return dict(release_actions=len(shots), hit_releases=sum(n > 0 for n in shots),
                contacts=sum(shots), unattributed_contacts=unmatched)


def engagement(rows, kind, threshold=None):
    """Estimate proximity from the recorded controller's horizontal distance thresholds."""
    if threshold is None:
        threshold = 955 if kind == 26 else 735
    near = ready = reacting = 0.0
    for a, b in zip(rows, rows[1:]):
        if not a[5] or not a[8] or a[8] != a[9]:
            continue
        x, _, z, mx, _, mz = a[10]
        if (x - mx) ** 2 + (z - mz) ** 2 > threshold ** 2:
            continue
        dt = b[0] - a[0]
        near += dt
        if a[1][0] == 64:
            reacting += dt
        elif a[12] and a[1][0] in (1, 2, 3, 16):
            ready += dt
    return dict(controller_range_cm=threshold, in_range_s=round(near, 2),
                drawn_in_range_s=round(ready, 2), reacting_in_range_s=round(reacting, 2))


def planted_pose(log):
    """Compare both boots and the lower tip to their positions at plant, through release."""
    first = None
    previous = previous_phase = -1
    releases = []
    for line in log.splitlines():
        if not line.startswith("[gb-pose] "):
            continue
        values = line.split()[1:]
        phase, tick, number, fired, yaw = map(int, values[:5])
        left, right, tip, stake = [tuple(map(float, values[i:i + 3])) for i in range(5, 17, 3)]
        # Even when the fired sample is missing, a new draw after recovery
        # has a new anchor. Never measure the walk between two plants.
        if phase == 2 and (first is None or previous_phase == 4
                           or tick < previous or number != first[0]):
            first = (number, left, right, stake, yaw)
            boots = tip_error = 0
        previous, previous_phase = tick, phase
        if first is None:
            continue
        boots = max(boots, dist(first[1], left), dist(first[2], right))
        tip_error = max(tip_error, dist(first[3], tip))
        if phase == 4 and fired:
            if number != first[0] + 1:
                raise ValueError("Unpaired rendered release")
            turn = ((yaw - first[4] + 32768) % 65536 - 32768) * 360 / 65536
            releases.append(dict(shot=number, turn_deg=round(turn, 3), boots_cm=round(boots, 5),
                                 tip_cm=round(tip_error, 5)))
            first = None
    return releases


def field_actions(rows, kind):
    """Read the selected shell or applied coating at each sampled firing action."""
    # The HBG launch action (5) can be shorter than the sampling interval.
    # Treat its immediate recoil (124) as the same event. Compare the total
    # with the separate per-frame launch log before accepting a repeat.
    def firing(action):
        return action[0] == 16 and (action[1] in (5, 124) if kind == 11 else action[1] == 0)

    shots = [a[21][0] for a, b in zip(rows, rows[1:]) if not firing(a[1]) and firing(b[1])]
    # The loaded slot can clear on the final coated shot. Read it before release.
    actions = dict(sampled_releases=len(shots),
                   loaded_slots={str(slot): shots.count(slot) for slot in sorted(set(shots))},
                   power_lv1_or_normal_lv2=sum(slot == (1 if kind == 11 else 0) for slot in shots))
    if kind != 26:
        return actions
    draws = {}
    for row in rows:
        if row[2] == 2 and row[1] == [16, 2] and row[5]:
            draws.setdefault(row[4][0], []).append(row)
    angles, shifts = [], []
    for batch in draws.values():
        initial = batch[0]
        if len(batch) < 2:
            continue
        for row in batch:
            yaw = (row[22] - initial[22] + 32768) % 65536 - 32768
            angles.append(abs(yaw) * 360 / 65536)
            shifts.append(max(abs(x - y) for x, y in zip(row[23], initial[23])))
    actions.update(max_sweep_degrees=round(max(angles), 3) if angles else None,
                   max_stake_axis_drift_cm=round(max(shifts), 3) if shifts else None)
    return actions


def plants(rows):
    # Count only sampled transitions to a confirmed release or an idle state.
    # Hunter reactions can displace the player as the lock is broken.
    draws = {}
    for i, row in enumerate(rows):
        if row[2] in (1, 2, 3) and row[4][0]:
            draws.setdefault(row[4][0], []).append(i)
    durations, drift = [], []
    interrupted = unresolved = 0
    for indices in draws.values():
        stable = [rows[i][10] for i in indices if rows[i][1] == [16, 2] and rows[i][5]]
        if stable:
            drift.append(max(max(p[axis] for p in stable) - min(p[axis] for p in stable)
                             for axis in (0, 2)))
        start = rows[indices[0]]
        if indices[-1] + 1 == len(rows):
            unresolved += 1
            continue
        nxt = rows[indices[-1] + 1]
        if nxt[4][0] != start[4][0]:
            unresolved += 1
        elif nxt[4][1] == start[4][1] + 1:
            durations.append(nxt[0] - start[0])
        elif not nxt[2] and (nxt[1][0] in (64, 256) or not nxt[5]):
            interrupted += 1
        else:
            unresolved += 1
    # One HP drop is counted at most once. These are timing associations,
    # since the native contact counter does not identify a particular actor.
    contacts = [b[0] for a, b in zip(rows, rows[1:]) if b[4][2] > a[4][2]]
    paired = [a[6] - b[6] for a, b in zip(rows, rows[1:]) if a[6] > b[6]
              and any(abs(b[0] - t) <= .15 for t in contacts)]
    return dict(starts=rows[-1][4][0], releases=rows[-1][4][1],
                contact_window_drops=paired,
                sampled_draws=len(draws), reaction_interruptions=interrupted,
                unresolved=unresolved, timed_releases=len(durations),
                median_draw_s=round(median(durations), 3) if durations else None,
                max_planted_drift_cm=max(drift, default=None))


def analyze(run, log):
    kind = run["gear"][0] & 31
    if kind not in WEAPONS or run["style"] != 0:
        raise ValueError("Expected one of the three Guild ranged loadouts")
    if (f"quest_prep quest {run['quest']} " not in log
            or any(s in log for s in ("[dummy] holding", "[dummy] summoned", "[control] emact"))):
        raise ValueError("Quest mismatch or controlled monster")
    if run["end"] not in ("target_zero", "third_faint", "limit", "manual cutoff"):
        raise ValueError("Incomplete, unloaded or invalid hunt")
    rows = run["rows"]
    meet = next((i for i, r in enumerate(rows) if r[8] and r[8] == r[9]), None)
    if meet is None:
        raise ValueError("Hunter never reached the target")
    approach = rows[meet][0] - rows[0][0]
    initial = rows[0][5]
    rows = rows[meet:]
    if (any(not 0 <= r[6] <= run["hp"] or not 0 <= r[5] <= 150 for r in rows)
            or any(a[0] > b[0] or a[6] == 0 for a, b in zip(rows, rows[1:]))):
        raise ValueError("Invalid HP data, area unload or out-of-order timestamps")
    summary = health(rows)
    if (summary["hp_end"] == 0) != (run["end"] == "target_zero"):
        raise ValueError("Missing target-zero confirmation")
    if run["end"] == "third_faint" and summary["faints"] != 3:
        raise ValueError("Third faint not confirmed")
    if run["end"] == "target_zero" and (rows[-2][6] > 500 or rows[-2][8] != rows[-2][9]):
        raise ValueError("Possible target unload at end of run")
    if summary["faints"] >= 3 and run["end"] != "third_faint":
        raise ValueError("Result conflicts with observed faints")
    # An already queued shot can finish after monster death. The renderer
    # requests the quest photo at death, before the post-hunt countdown.
    combat_log = log.partition("[vk] quest photo requested")[0] if run["end"] == "target_zero" else log
    ranges = run.get("setup", {}).get("ranges", {})
    result = dict(tag=run["tag"], quest=run["quest"], species=run["species"],
                  weapon=WEAPONS[kind], attack=run["attack"][0], affinity=run["attack"][1],
                  outcome=run["end"], kill_s=summary["seconds"] if not summary["hp_end"] else None,
                  approach_s=round(approach, 3), start_hunter_hp=initial, meeting_hp=rows[0][5],
                  engagement=engagement(rows, kind, ranges.get(str(kind))),
                  total=summary, projectiles=projectiles(combat_log, kind, run["actor"]))
    if run.get("setup", {}).get("policy") == "field-1":
        if ("[gb-link] callbacks=1" not in log or "[gb-pivot] attach=1" not in log
                or "unrecognized Greatbow build" in log):
            raise ValueError("Missing Greatbow feedback or pivot hooks")
        result["field"] = field_actions(rows, kind)
        if kind == 26:
            result["field"]["poses"] = planted_pose(combat_log)
        result["field"]["target_death"] = any(
            int(actor, 16) == int(run["actor"], 16)
            for actor in re.findall(r"\[em\] ([\da-fA-F]+) set action 11:0 ", log))
        result["field"]["quest_photo"] = "[vk] quest photo requested" in log
        result["field"]["controller_sha256"] = run.get("controller_sha256")
        result["field"]["evade_requests"] = sum("B 7 3" in entry for entry in run.get("inputs", []))
        result["field"]["roll_actions"] = sum(a[1] != [1, 6] and b[1] == [1, 6]
                                              for a, b in zip(rows, rows[1:]))
        result["field"]["samples_match_log"] = (
            result["field"]["sampled_releases"] == result["projectiles"]["release_actions"])
    if "live_armor" in run:
        result["live_armor"] = run["live_armor"]
        result["setup"] = run["setup"]
    if kind == 26:
        result["plants"] = plants(rows)
        result["release_count_agrees"] = (result["plants"]["releases"]
                                          == result["projectiles"]["release_actions"])
    first_faint = next((r[0] - rows[0][0] for r in rows if r[5] == 0), None)
    result["first_faint_s"] = round(first_faint, 3) if first_faint is not None else None
    for sec in (60, 180, 300):
        if rows[-1][0] - rows[0][0] >= sec:
            window = [r for r in rows if r[0] <= rows[0][0] + sec]
            if window[-1][0] - window[0][0] >= sec - 1:
                result[f"first_{sec}s"] = health(window)
    return result


def validate_match(runs):
    """Require a complete three-weapon set with verified live gear."""
    if len(runs) != 3 or {r["gear"][0] & 31 for r in runs} != set(WEAPONS):
        raise ValueError("Supply one run for each ranged weapon")
    settings = []
    for run in runs:
        cfg = run.get("setup", {})
        if not cfg.get("armor") or not run.get("live_armor") or not run.get("worn_slots"):
            raise ValueError("No live armor verification")
        if run.get("end") == "manual cutoff":
            raise ValueError("Manually stopped run in matched set")
        if run["rows"][0][8] != cfg["area"]:
            raise ValueError("Unexpected starting area")
        series, level = cfg["armor"]
        expected = [[part + 32 * (level - 1), series] for part in range(1, 6)]
        if (series <= 0 or run["live_armor"] != expected or len(run["worn_slots"]) != 7
                or len(set(run["worn_slots"][:6])) != 6 or 65535 in run["worn_slots"][:6]):
            raise ValueError("Missing or different in-game armor")
        kind, weapon, level = cfg["gear"]
        if run["gear"] != [kind + 32 * (level - 1), weapon] or run["quest"] != cfg["quest"]:
            raise ValueError("Wrong live quest or weapon")
        settings.append((run["quest"], run["species"], run["style"], cfg["area"],
                         cfg["stage"], cfg["armor"], cfg["duration"], run["rows"][0][5],
                         cfg.get("policy"), cfg.get("ranges")))
    if any(x != settings[0] for x in settings):
        raise ValueError("Mismatched quest, target, style, area, armor, time limit or starting HP")


def validate_repeats(reports):
    """Require repeated independently recorded clears under the same field policy."""
    by_weapon = {name: [] for name in WEAPONS.values()}
    if len({r["tag"] for r in reports}) != len(reports):
        raise ValueError("Repeated recording")
    for r in reports:
        field = r.get("field", {})
        if not (r["outcome"] == "target_zero" and field.get("quest_photo") and field.get("target_death")
                and field.get("controller_sha256") and field["samples_match_log"]
                and field["power_lv1_or_normal_lv2"] and r["projectiles"]["hit_releases"]
                and not r["projectiles"]["unattributed_contacts"]):
            raise ValueError("Unconfirmed clear, ammunition or contact")
        if r["weapon"] == "Greatbow" and not (
                r["release_count_agrees"] and field["max_sweep_degrees"]
                and r["plants"]["timed_releases"]
                and [p["shot"] for p in field["poses"]] == list(range(1, r["plants"]["releases"] + 1))):
            raise ValueError("No confirmed planted pivot and release")
        by_weapon[r["weapon"]].append(r)
    sizes = {len(batch) for batch in by_weapon.values()}
    if len(sizes) != 1 or min(sizes) < 2:
        raise ValueError("Supply at least two complete matched sets")
    for batch in by_weapon.values():
        first = batch[0]
        for r in batch[1:]:
            if any(r[k] != first[k] for k in ("quest", "species", "setup", "attack",
                                              "affinity", "start_hunter_hp")):
                raise ValueError("Loadout or quest changed between repeats")
    if len({r["field"]["controller_sha256"] for r in reports}) != 1:
        raise ValueError("Controller changed between runs")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs", type=Path, nargs="+")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--matched", action="store_true", help="Require three comparable runs")
    mode.add_argument("--repeated", action="store_true",
                      help="Check ordered groups of three matched field clears")
    args = parser.parse_args()
    runs = []
    reports = []
    for path in args.runs:
        run = json.loads(path.read_text(encoding="utf-8"))
        report = analyze(run, path.with_suffix(".log").read_text(encoding="utf-8", errors="replace"))
        reports.append(report)
        if args.repeated:
            runs.append(run)
            if len(runs) == 3:
                validate_match(runs)
                runs.clear()
        elif args.matched:
            runs.append(run)
    if args.repeated:
        if runs:
            parser.error("Incomplete set of three recordings")
        validate_repeats(reports)
    elif args.matched:
        validate_match(runs)
    print(json.dumps(reports, indent=2))


if __name__ == "__main__":
    main()
