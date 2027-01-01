"""Audit the Diablos exit and part-selection retest against the openings hunter."""
import argparse
from collections import Counter
import json
from math import hypot
from pathlib import Path
import re

from audit_greatbow_diablos import BUILDS, FEEDBACK
from audit_greatbow_handling import measure_guild
from audit_greatbow_openings import CONTROLLER as OPENINGS, account, inspect, metrics
from audit_greatbow_roster import require
from greatbow_exit import TAIL, WINGS
from greatbow_exit_recorder import CONTROLLER, RECORDER


def region(bone):
    if bone in TAIL:
        return "tail"
    if bone in WINGS:
        return "wing"
    return "stomach" if bone == 1 else "center"


def part_counter(before, after, loss):
    # A break group is coarser than the specific shot hitzone. Reject ties
    # and stale values from earlier contacts, including repeated equal damage.
    if not loss or len(after) < 34:
        return None
    candidates = [i for i, (a, b) in enumerate(zip(before[33], after[33]))
                  if b == loss and a != b]
    return candidates[0] if len(candidates) == 1 else None


def pending_part(samples, shot, loss):
    """Pending stagger counters can clear before the normal HP observation."""
    if not loss:
        return None
    found = set()
    for i, (a, b) in enumerate(zip(samples, samples[1:])):
        if b[1] != shot or b[2] != a[2] + 1:
            continue
        near = [v for v in samples[i+1:] if v[1:3] == b[1:3] and 0 <= v[0]-b[0] <= .12]
        if not any(a[3]-v[3] == loss for v in near):
            continue
        for v in near:
            found.update(k for k, n in enumerate(v[4]) if n == loss and a[4][k] != n)
    return next(iter(found)) if len(found) == 1 else None


def trace(rows, contacts, events, aims, parts=()):
    result = []
    for i, (a, b) in enumerate(zip(rows, rows[1:])):
        draw, shot = b[4][:2]
        if shot == a[4][1]:
            continue
        require(shot == len(result)+1 and shot <= len(contacts), "Skipped launch")
        until = b[0]+2
        sample = [b]
        for j in range(i+2, len(rows)):
            row = rows[j]
            if row[0] > until or row[4][1] != shot:
                break
            sample.append(row)
            if not row[5]:
                break
        losses = [max(0, u[5]-v[5]) for u, v in zip(sample, sample[1:])]
        complete = sample[-1][0] >= until-.16 or not sample[-1][5]
        first = b[10]
        distance = hypot(first[0]-first[3], first[2]-first[5])
        moved = max(hypot(r[10][0]-first[0], r[10][2]-first[2]) for r in sample)
        step = sample[-1][14][8] - a[14][8]
        require(step in (0, 1), "Unexpected step count")
        inputs = [e[1] for e in events if e[1] in ("step input", "flank", "exit roll")
                  and e[2] == shot and b[0]-.1 <= e[0] <= until+.35]
        late = [entry for entry in aims if entry[0] == draw and entry[1] >= 90]
        target = region(late[-1][2]) if late else "untracked"
        zone, damage = None, None
        if contacts[shot-1] == 1:
            # Restrict to one visible HP change adjacent to the contact counter.
            pairs = list(zip([a]+sample, sample))
            times = [v[0] for u, v in pairs if v[4][2] > u[4][2]]
            hp = [(u, v) for u, v in pairs if u[6] > v[6] and len(times) == 1
                  and -.12 <= v[0]-times[0] <= .35]
            if len(hp) == 1:
                u, v = hp[0]
                damage = u[6]-v[6]
                zone = part_counter(u, v, damage)
                pending = pending_part(parts, shot, damage)
                if pending is not None:
                    require(zone in (None, pending), "Part observations disagree")
                    zone = pending
        result.append(dict(shot=shot, draw=draw, at=b[0], motion=b[18], distance=round(distance),
                           height_difference=first[1]-first[4],
                           step=step, requested="step input" in inputs, roll_input="exit roll" in inputs,
                           flank_input="flank" in inputs, moved=round(moved), complete=bool(complete),
                           rolled=any(v[1] == [1, 6] for v in sample),
                           lost=sum(losses), heavy=any(n >= 30 for n in losses),
                           hit=bool(contacts[shot-1]), last_aim=target, part=zone, hp_drop=damage))
    require(len(result) == len(contacts), "Incomplete shot history")
    return result


def trial(path, revised):
    d = json.loads(path.read_text())
    if revised:
        m = re.fullmatch(r"great_26_3_NewFieldPrecisionCueExit([A-Z])0-1002-1", path.stem)
        require(m and d["openings_hash"] == OPENINGS and d["exit_hash"] == CONTROLLER,
                "Unexpected controller")
        r, rows = measure_guild(path, "Exit", m[1], 1002, BUILDS["Precision"], FEEDBACK,
                                False, recorder=RECORDER)
        account(r, rows, d["events"])
    else:
        r = inspect(path, True)
    return account_exit(r, d, path)


def account_exit(r, d, path):
    """Reconcile native release events identically for later Diablos trials."""
    r["burst_hp"] = sum(b[29][13] for a, b in zip(d["rows"], d["rows"][1:])
                        if b[29][9] == a[29][9] + 1)
    sidecar = path.with_suffix(".parts")
    parts = [json.loads(line) for line in sidecar.read_text().splitlines()] if sidecar.exists() else []
    r["exit_samples"] = trace(d["rows"], r["contacts_by_release"], d["events"],
                              d.get("aim_log", []), parts)
    require(sum(x["step"] for x in r["exit_samples"]) == d["rows"][-1][14][8],
            "Step outside a release")
    return r


def totals(runs):
    data = metrics(runs)
    shots = [s for r in runs for s in r["exit_samples"]]
    full = [s for s in shots if s["complete"]]
    data["post_shot"] = dict(samples=len(full), lost=sum(s["lost"] for s in full),
                             heavy=sum(s["heavy"] for s in full),
                             hurt=sum(s["lost"] > 0 for s in full),
                             moved_300=sum(s["moved"] >= 300 for s in full))
    linked = [s["hp_drop"] for s in shots if s["hp_drop"]]
    data["linked"] = dict(hits=len(linked), total=sum(linked),
                          per_min=round(60*sum(linked)/data["seconds"], 1),
                          mean=round(sum(linked)/len(linked), 1) if linked else None)
    for key in ("requested", "step", "roll_input", "flank_input", "rolled"):
        data[key] = sum(s[key] for s in shots)
    data["burst_hp"] = sum(r["burst_hp"] for r in runs)
    data["unassigned_hp"] = data["net_hp"] - sum(linked) - data["burst_hp"]
    data["post_shot"]["mean_hp_loss"] = round(sum(s["lost"] for s in full)/len(full), 2) if full else None
    data["targets"] = dict(Counter(s["last_aim"] for s in shots))
    data["part_counters"] = dict(Counter(str(s["part"]) for s in shots if s["hit"]))
    return data


def collect(base, folder):
    runs, groups, excluded = [], {}, []
    for root, name in ((base, "Openings"), (folder, "Exit")):
        current = []
        for q, area, tag, weapon, stage in json.loads((root/"cohort.json").read_text()):
            require((q, area, weapon, stage) == (1002, 0, 26, 22), "Unexpected setup")
            r = trial(root / f"great_26_3_{tag}-1002-1.json", name == "Exit")
            require(not r["ammo"]["nonpreferred_first_stack"], "Uncoated shot")
            current.append(r)
        require(len(current) == len({r["tag"] for r in current}) == 6, "Incomplete cohort")
        groups[name] = totals(current)
        runs.extend(current)
    require(all(r["policies"] == runs[0]["policies"] for r in runs), "Changed shared controllers")
    included = {r["tag"] for r in runs}
    for p in sorted(folder.glob("great_26_3_*-1.json")):
        if p.stem in included:
            continue
        d = json.loads(p.read_text())
        if d["end"] in ("preparation", "approach") and not d["rows"][-1][4][0]:
            excluded.append(dict(tag=p.stem, end=d["end"]))
        else:
            r = trial(p, True)
            require(r["ammo"]["nonpreferred_first_stack"], "Unexplained exclusion")
            excluded.append(dict(tag=p.stem, end=r["outcome"], ammo=r["ammo"], net_hp=r["net_hp"]))
    return dict(controller=CONTROLLER, recorder=RECORDER, groups=groups, runs=runs, exclusions=excluded)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("folder", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    report = collect(args.baseline, args.folder)
    args.output.write_bytes((json.dumps(report, indent=2)+"\n").encode())
    print(json.dumps(report["groups"], indent=2))
