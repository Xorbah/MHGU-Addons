"""Audit the four pinned Guild trial images against the same prepared HR roster."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re

from audit_greatbow_full import outcome_checks
from audit_greatbow_high_rank import QUESTS, summarize, trial_metrics, validate
from audit_greatbow_prepared import preparation, window
from audit_greatbow_roster import require
from greatbow_prepared import loadout

BUILDS = {
    "control": "624294445110040d108b3e915f3649ae3508f4eaff8503e778f9fe465fd785be",
    "damage": "090b4e4e77f9adadfd0323c05277d93e45f385acce98c2577c3a06add26195ba",
    "velocity": "be8a0037d7308d85a998df04330885969fd6054487474474aae165c20649f594",
    "recovery": "36d92efeb0053aa3a692bf623fcf6ffa3d398d6f266f16b1cac3187d0f648036",
}


def releases(rows):
    # Read the shot captured at action commit. A missed arrow leaves the
    # previous contact's motion value in gb_last_motion.
    seen = {}
    for row in rows:
        number = row[4][1]
        if row[2] != 4 or not number or number in seen:
            continue
        motion, ticks, _ = row[31]
        seen[number] = (motion, ticks)
    return Counter(seen.values())


def inspect(path):
    d = json.loads(path.read_text())
    log = path.with_suffix(".log").read_text(errors="replace")
    match = re.fullmatch(r"great_26_3_NewField([A-Z][a-z]+)[A-Z]+0-(\d+)-1", path.stem)
    require(match and d["tag"] == path.stem and d["style"] == 0 and
            d["setup"]["gear"] == [26, 1, 3] and int(match[2]) == d["quest"],
            "Expected a Guild Greatbow trial")
    mode = match[1].lower()
    require(mode in BUILDS, "Unknown balance profile")
    name, kind, _ = validate(d, log, camp_slots=loadout(26, 0), expected_build=BUILDS[mode])
    first = preparation(d)
    rows = d["rows"]
    result = trial_metrics(d, log, name, kind, outcome_checks(d, log))
    shots = releases(rows)
    # A close-range impact can precede the move log inside a single frame.
    # Count target contacts directly, without assigning them to the prior shot.
    ammo = result["ammo"]
    require(not ammo["nonpreferred_first_stack"], "Wrong loaded coating")
    result["target_contacts"] = ammo["contacts"] + ammo["unmatched"]
    result["unsampled_recoveries"] = rows[-1][4][1] - sum(shots.values())
    require(result["unsampled_recoveries"] >= 0, "Inconsistent release counter")
    result["field_controller"] = d["field_sha256"]
    result["policies"] = d["policies"]
    result.update(profile=mode, met=first[0], first_90=window(rows, first),
                  live_releases=[dict(motion=m, recovery=t, count=n)
                                 for (m, t), n in sorted(shots.items())],
                  controller=d["policy_hash"])
    result["confirmed_drinks"] = sum(a[5] > 0 and b[5]-a[5] >= 20 and a[0] >= first[0]
                                     and [1, 85] in (a[1], b[1]) for a, b in zip(rows, rows[1:]))
    return result


def aggregate(runs):
    require(len({(r["controller"], r["recorder"]) for r in runs}) == 1,
            "Mixed hunters or recorders")
    require(all(r["field_controller"] == runs[0]["field_controller"] and
                r["policies"] == runs[0]["policies"] for r in runs), "Mixed targeting policies")
    cells = Counter((r["profile"], r["quest"]) for r in runs)
    require(set(cells) == {(m, q) for m in BUILDS for q in QUESTS} and
            len(set(cells.values())) == 1, "Unbalanced trial grid")
    groups = {}
    for mode in BUILDS:
        group = [r for r in runs if r["profile"] == mode]
        summary = summarize(group)
        summary["target_contacts"] = sum(r["target_contacts"] for r in group)
        summary["unsampled_recoveries"] = sum(r["unsampled_recoveries"] for r in group)
        summary["hits_matched_after_move"] = summary.pop("hits")
        summary["unmatched_contacts"] = sum(r["ammo"]["unmatched"] for r in group)
        groups[mode] = summary
    return dict(builds=BUILDS, groups=groups, runs=runs)


def native_results(folder):
    """Compare identical listed-attack cases at both relocation addresses."""
    samples = {}
    for mode, digest in BUILDS.items():
        report = json.loads((folder/mode/"validation.json").read_text())
        require(report["status"] == "passed" and report["native_instructions_executed"]
                and report["nso_sha256"] == digest, f"Unverified native image {mode}")
        a, b = report["slides"]
        cases = a["greatbow_contacts"]
        require(a["main_slide"] != b["main_slide"] and len(cases) == 24
                and cases == b["greatbow_contacts"], "Inconsistent relocated contacts")
        samples[mode] = cases
    control = samples["control"]
    require(samples["velocity"] == samples["recovery"] == control,
            "Non-damage trial changed contact power")
    require(control[21:] == samples["damage"][21:], "Special shot changed")
    pairs = []
    for a, b in zip(control[:21], samples["damage"][:21]):
        power = b["power_per_contact"]
        require(a["buffered"] and not a["style"] and power > a["power_per_contact"]
                and dict(a, power_per_contact=power) == b, "Unexpected ordinary shot change")
        pairs.append(dict(weapon=a["name"], attack=a["raw"],
                          control=a["power_per_contact"], damage=power))
    return dict(ordinary=pairs, preserved_specials=control[21:])


def collect(folder):
    paths = [folder/f"great_26_3_{group}-{quest}-1.json"
             for quest, _, group, _, _ in json.loads((folder/"cohort.json").read_text())]
    require(len(paths) == len(set(paths)), "Duplicate trial")
    return dict(aggregate([inspect(path) for path in paths]), native=native_results(folder))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    data = collect(args.folder)
    args.output.write_text(json.dumps(data, indent=2)+"\n", encoding="utf-8")
    print(json.dumps(data["groups"], indent=2))
