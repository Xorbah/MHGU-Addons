"""Validate the repeated camp-start hunts and export anonymous results."""
import argparse
from collections import Counter
import json
from pathlib import Path
from statistics import median

from audit_greatbow_brace import BUILDS
from audit_greatbow_full import outcome_checks
from audit_greatbow_high_rank import QUESTS, summarize, trial_metrics, validate
from audit_greatbow_roster import require
from greatbow_prepared import loadout

CELLS = {(26, 2), (26, 4), (17, 0), (11, 0), (9, 0)}


def preparation(d):
    rows = d["rows"]
    require(len(rows) >= 2 and rows[0][5:9] == [100, d["hp"], 600, 0], "Missing camp start")
    require("prepared" in d and "met" in d and d["inputs"], "Missing preparation or encounter")
    t, hp, current, cap, _, cold = d["prepared"]
    require(hp == 150 and current == cap == 900 and 0 < t < d["met"] and
            cold == int(d["setup"]["stage"] == 22), "Incorrect supplies")
    before = [r for r in rows if r[0] <= t+.2]
    require(all(r[8] == 0 and r[5] > 0 for r in before) and
            any(r[5] == 150 and r[7] == r[13] == 900 for r in before) and
            any(r[1] == [1, 85] for r in before) and
            any(k == "ancient" and s <= t for s, k in d["wheel"]), "Unverified Ancient Potion")
    if cold:
        require(any(k == "cold" and s <= t for s, k in d["wheel"]), "Missing Cold Drink")
    start = next((r for r in rows if r[8] and r[8] == r[9]), None)
    require(start and abs(start[0]-d["met"]) < .25 and start[5] == 150, "Missing engagement")
    return start


def window(rows, start, seconds=90):
    subset = [r for r in rows if start[0] <= r[0] <= start[0]+seconds]
    last = subset[-1]
    return dict(seconds=round(last[0]-start[0], 3), net_hp=start[6]-last[6],
                gross_hp=sum(max(0, a[6]-b[6]) for a, b in zip(subset, subset[1:])),
                faints=sum(a[5] > 0 == b[5] for a, b in zip(subset, subset[1:])),
                starts=last[4][0]-start[4][0], releases=last[4][1]-start[4][1],
                complete=rows[-1][0] >= start[0]+seconds)


def vaults(rows):
    # Require airborne contact, landing, a new draw, then its release.
    # The last motion value persists through misses. Sample it only on
    # new contact, and keep a nearby target HP drop as separate evidence.
    events = []
    active = None
    pending = None
    for a, b in zip(rows, rows[1:]):
        if pending and (b[0]-pending["release"] > 1 or b[4][0] > a[4][0] or b[8] != b[9]):
            pending = None
        if not b[5] or b[1][0] >= 64 or b[8] != b[9]:
            active = None
        elif b[1] == [1, 236] and a[1] != b[1]:
            active = dict(vault=b[0])
            events.append(active)
        elif active is not None:
            if b[1] == [1, 266]:
                active.setdefault("landing", b[0])
            if b[4][0] > a[4][0]:
                if "plant" in active or "landing" not in active or b[0]-active["landing"] > 2.5:
                    active = None
                    continue
                active["plant"] = b[0]
            if b[4][1] > a[4][1]:
                if "plant" in active:
                    active.update(release=b[0])
                    pending = active
                active = None
        if pending and b[4][2] > a[4][2] and "contact" not in pending:
            pending.update(contact=b[0], motion=b[27])
        if pending and "contact" in pending and b[0]-pending["contact"] <= .15 and b[6] < a[6]:
            pending["nearby_hp_drop"] = a[6]-b[6]
            pending = None
    return events


def inspect(path):
    d = json.loads(path.read_text())
    log = path.with_suffix(".log").read_text(errors="replace")
    kind, style = d["setup"]["gear"][0], d["style"]
    require((kind, style) in CELLS and d["tag"] == path.stem, "Unexpected participant")
    slots = loadout(kind, style)
    name, _, _ = validate(d, log, camp_slots=slots)
    rows = d["rows"]
    first = preparation(d)
    h = outcome_checks(d, log)
    r = trial_metrics(d, log, name, kind, h)
    r.update(met=first[0], hp_at_meeting=first[5], prepared_at=d["prepared"][0],
             prepared_hp=d["prepared"][1], prepared_stamina=d["prepared"][2],
             first_90=window(rows, first), controller=d["policy_hash"],
             defensive_inputs=sum(e[1] == "evade art input" for e in d["events"]),
             events=dict(Counter(e[1] for e in d["events"])),
             observed_spends=[sum(a[28][i] == a[28][i+3] > 0 and b[28][i] == 0
                                  and a[5] > 0 and b[5] > 0 and a[8] == b[8] == b[9]
                                  for a, b in zip(rows, rows[1:])) for i in range(3)])
    r["confirmed_drinks"] = sum(a[5] > 0 and b[5]-a[5] >= 20 and a[0] >= first[0] and
                                [1, 85] in (a[1], b[1]) for a, b in zip(rows, rows[1:]))
    if style == 2:
        r["vaults"] = vaults(rows)
    return r


def collect(folder):
    trials = []
    for q, area, group, kind, stage in json.loads((folder/"cohort.json").read_text()):
        paths = list(folder.glob(f"*_{kind}_*_{group}-{q}-1.json"))
        require(len(paths) == 1, f"Missing or duplicated recording {group} {kind} {q}")
        r = inspect(paths[0])
        require((r["quest"], r["style"], r["kind"], area, stage) ==
                (q, int(group[-1]), kind, 0, QUESTS[q][3]), "Schedule mismatch")
        require(group.startswith("NewFieldPrepared") and len(group) == len("NewFieldPreparedA0"),
                "Unexpected recording group")
        r["repeat"] = group[-2]
        trials.append(r)
    require(Counter((r["quest"], r["kind"], r["style"], r["repeat"]) for r in trials) ==
            Counter((q, kind, style, rep) for q in QUESTS for kind, style in CELLS for rep in "AB"),
            "Incomplete repeated comparison")
    require(len({(r["controller"], r["recorder"]) for r in trials}) == 1, "Controller changed")
    groups = {}
    for kind, style in sorted(CELLS):
        rs = [r for r in trials if (r["kind"], r["style"]) == (kind, style)]
        name = rs[0]["style_name"] if kind == 26 else rs[0]["weapon"]
        times = [r["health"]["seconds"] for r in rs if r["outcome"] == "target_zero"]
        groups[name] = dict(summarize(rs), median_clear_s=median(times) if times else None,
                            first_90_net_hp=sum(r["first_90"]["net_hp"] for r in rs
                                                if r["first_90"]["complete"]))
    seen = {r["tag"] for r in trials}
    excluded = []
    for path in sorted(folder.glob("*-1.json")):
        if path.stem in seen:
            continue
        d = json.loads(path.read_text())
        require("Prepared" not in path.stem, "Unscheduled comparison run")
        excluded.append(dict(tag=path.stem, outcome=d["end"], seconds=d["elapsed"],
                             reason="setup" if d["setup"]["duration"] < 3100 else "controller pilot"))
    return dict(build=BUILDS["revised"], groups=groups, trials=trials, excluded=excluded)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("captures", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.write_bytes((json.dumps(collect(args.captures), indent=2, allow_nan=False)+"\n").encode())
