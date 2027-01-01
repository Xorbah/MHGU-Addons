"""Reconcile Guild guard trials against live weapon counters and quest logs."""
import argparse
from collections import Counter
import json
from pathlib import Path

from audit_greatbow_full import aggregate, inspect
from audit_greatbow_roster import require

IMAGES = {
    "control": "624294445110040d108b3e915f3649ae3508f4eaff8503e778f9fe465fd785be",
    "guard": "b13ca41c9fa01261a70a2a65634b721aa7e965e78ae665abf3ac2be5f54df6e5",
    "precision": "d846e8954ad65b274c177f221f7a39a030897b0e4dbf63fddd73d2b38b75ae92",
}
IMPACTS = {1, 2, 3, 4, 5, 17}


def interruptions(rows):
    """Last sampled phase before a reaction. Do not infer the source of damage."""
    last = {}
    for i, row in enumerate(rows):
        if row[2] in (1, 2, 3) and row[4][0]:
            last[row[4][0]] = i
    results = Counter()
    for draw, i in last.items():
        if i+1 == len(rows):
            continue
        a, b = rows[i:i+2]
        if b[4][0] != draw or b[4][1] != a[4][1] or b[2]:
            continue
        group, reaction = b[1]
        if group not in (64, 256) and b[5]:
            continue
        if not b[5] or group == 256:
            results["faint"] += 1
        elif a[2] != 2:
            results["plant_or_hold"] += 1
        elif reaction in IMPACTS:
            results["ordinary_during_pull"] += 1
        else:
            results["other_during_pull"] += 1
    return results


def guard_events(rows, *, counter=28, contacts=None):
    # Count only a release on the same plant. A later successful shot
    # cannot retroactively redeem an interrupted or abandoned draw.
    events = {}
    for a, b in zip(rows, rows[1:]):
        draw = b[4][0]
        delta = b[counter] - a[counter]
        require(delta in (0, 1), "Lost or reset guard counter")
        if delta:
            require(draw and draw not in events, "Second guard on a single plant")
            events[draw] = dict(draw=draw, at=b[0], hp_before=a[5], hp_after=b[5],
                                released=False)
        if draw in events and b[4][1] > a[4][1]:
            events[draw]["released"] = True
            if contacts is not None:
                require(b[4][1] == a[4][1] + 1 and b[4][1] <= len(contacts),
                        "Missing shot after guard")
                events[draw]["hit"] = bool(contacts[b[4][1] - 1])
    require(len(events) == rows[-1][counter], "Guard tally mismatch")
    return list(events.values())


def analyze(path, profile):
    result = inspect(path, expected_build=IMAGES[profile])
    d = json.loads(path.read_text())
    require(d["style"] == 0 and d["setup"]["gear"] == [26, 1, 2], "Wrong test hunter")
    rows = d["rows"]
    events = guard_events(rows)
    require(not events or profile == "guard", "Unexpected passive resistance")
    breakdown = interruptions(rows)
    require(sum(breakdown.values()) == result["draws"]["reaction_interruptions"],
            "Inconsistent interrupted draw count")
    # gb_last_motion persists after a miss. Read the committed shot instead.
    result.pop("last_motion_samples", None)
    committed = {}
    for row in rows:
        if row[2] == 4 and row[4][1] and row[29]:
            committed.setdefault(row[4][1], row[29][0])
    ammo = result["ammo"]
    result.update(profile=profile, guard_events=events, interruptions=dict(breakdown),
                  committed_motion=dict(Counter(map(str, committed.values()))),
                  target_contacts=ammo["contacts"] + ammo["unmatched"])
    return result


def direct_check(path):
    """Read a short operator-driven capture separately from the scripted grid."""
    d = json.loads(path.read_text())
    log = path.with_suffix(".log").read_text(errors="replace")
    require(d["setup"]["build"] == IMAGES["guard"] and d["setup"]["policy"] == "direct"
            and d["style"] == 0 and d["species"] == 85 and d["quest"] == 206
            and not d["inputs"] and d["end"] == "manual cutoff"
            and "[gb-pivot] attach=1" in log and "[gb-link] callbacks=1" in log
            and "[dummy] holding" not in log and "[dummy] summoned" not in log
            and "[control] emact" not in log, "Unexpected direct setup")
    rows = d["rows"]
    commands = (path.with_suffix("")/"direct.txt").read_text().splitlines()
    require(commands, "Missing operator input record")
    return dict(operator_inputs=len(commands), first_input_s=float(commands[0].split()[0]),
                seconds=d["elapsed"], faints=d["faints"], starts=rows[-1][4][0],
                releases=rows[-1][4][1], contacts=rows[-1][4][2], net_hp=d["hp"]-rows[-1][6],
                guard_events=guard_events(rows))


def collect(folder):
    groups = {}
    runs = []
    for profile, digest in IMAGES.items():
        verification = json.loads((folder/profile/"validation.json").read_text())
        require(verification["nso_sha256"] == digest and verification["status"] == "passed"
                and verification["native_instructions_executed"], "Unverified native image")
        group = [analyze(folder/f"great_26_2_New{profile.title()}{rep}0-206-1.json", profile)
                 for rep in ("A", "B")]
        runs.extend(group)
        summary = aggregate(group)
        for field in ("starts", "releases", "reaction_interruptions", "unresolved"):
            summary[field] = sum(r["draws"][field] for r in group)
        guards = [e for r in group for e in r["guard_events"]]
        summary.update(guards=len(guards), guarded_releases=sum(e["released"] for e in guards),
                       contacts=sum(r["target_contacts"] for r in group))
        groups[profile] = summary
    require(all(r["policy"] == runs[0]["policy"] and r["recorder"] == runs[0]["recorder"]
                for r in runs), "Mixed controller or recorder versions")
    direct = [direct_check(p) for p in sorted(folder.glob("great_26_2_NewGuardDirect*0-206-1.json"))]
    return dict(builds=IMAGES, groups=groups, runs=runs, direct_checks=direct)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    report = collect(args.folder)
    args.output.write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8")
    print(json.dumps(report["groups"], indent=2))
