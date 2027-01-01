"""Audit full-draw Guild power with the same Range inputs and Diablos setup."""
import argparse
from collections import Counter
import json
from pathlib import Path
from statistics import median

from audit_greatbow_diablos import BUILDS, FEEDBACK
from audit_greatbow_precision import CONTACT, contact_counts
from audit_greatbow_range import POWER, POWER_FEEDBACK, compare_ranges, inspect_range
from audit_greatbow_roster import require
from audit_greatbow_sight import summary
from greatbow_range_recorder import CONTROLLER, RECORDER


def other_targets(log, target):
    actors = {m[1] for m in CONTACT.finditer(log) if int(m[1], 16) != int(target, 16)}
    return Counter(i for actor in actors for i, n in enumerate(contact_counts(log, actor)[0], 1)
                   for _ in range(n))


def siege_damage(run, shot, motion, contacts):
    """Only credit repeated contacts verified by both the shell log and native Art counters."""
    require(run["art_samples"] and run["contacts_by_release"][shot-1] == len(contacts),
            "Unverified piercing contacts")
    art = contacts[0][1][29][12]
    require(74 <= art <= 76 and motion == 100+15*(art-74), "Unexpected piercing Art")
    drops = []
    for i, (a, b, prior) in enumerate(contacts):
        expected = 50+10*(art-74) if i else motion
        # The recorder reads the global hit count before the Art counters.
        # A split read can show the Art advancing one sample ahead of the
        # global count. Require both edges on this shot and the same motion.
        split = (prior is not None and prior[4][1:3] == a[4][1:3] and a[4][1] == shot
                 and 0 < b[0]-prior[0] <= .18 and prior[29][7]+1 == a[29][7] == b[29][7]
                 and a[29][12] == art and a[27] == expected)
        require(b[29][12] == art and (b[29][7] == a[29][7]+1 or split)
                and b[27] == expected, "Unverified Siegebreaker contact")
        drops.append(a[6]-b[6])
    # Only link damage when every individual impact has a simultaneous HP drop.
    return drops if all(n > 0 for n in drops) else None


def label_releases(run, rows, power, others=None):
    """Pair the release record with its contact independently of the recovery phase."""
    releases, contacts = {}, {}
    for index, (a, b) in enumerate(zip(rows, rows[1:])):
        shot = b[4][1]
        if shot and b[2] == 4 and b[31]:
            releases.setdefault(shot, b[31][:2])
        if b[4][2] > a[4][2]:
            require(shot and b[4][2] == a[4][2]+1, "Ambiguous contact")
            contacts.setdefault(shot, []).append((a, b, rows[index-1] if index else None))
    require(len(releases) == len(run["exit_samples"]), "Incomplete release capture")
    for item in run["exit_samples"]:
        n = item["shot"]
        motion, recovery = releases[n]
        item["other_contact"] = bool(others and others.get(n))
        require((item["hit"] or item["other_contact"]) == (n in contacts),
                "Unmatched target contact")
        impacts = contacts.get(n, [])
        if len(impacts) > 1:
            require(not item["other_contact"], "Ambiguous contact")
            drops = siege_damage(run, n, motion, impacts)
            item["contact_hp"] = drops
            item["hp_drop"] = sum(drops) if drops else None
        elif impacts:
            require(impacts[0][1][27] == motion, "Motion changed between release and hit")
        item.update(motion_value=motion, recovery=recovery)
        if run["art_samples"] == 0:
            require(motion in ((132, 190, 195, 200) if power else (132, 180, 185, 190)),
                    "Unexpected ordinary release value")
            require(recovery in (32, 24), "Changed recovery")
    return run


def inspect(path, power, *, tempo=False, escape=False, shorter=False, release108=False, evade108=False):
    run = inspect_range(path, power=power, tempo=tempo, escape=escape, shorter=shorter, release108=release108, evade108=evade108)
    d = json.loads(path.read_text())
    require(d["setup"]["ammo"] == [208, 50], "Unexpected ammunition")
    run["profile"] = "draw108" if shorter else "power" if power else "precision"
    log = path.with_suffix(".log").read_text(errors="replace").partition("[vk] quest photo requested")[0]
    return label_releases(run, d["rows"], power, other_targets(log, d["actor"]))


def describe(runs):
    result = summary(runs)
    result["positioning"] = compare_ranges(runs)
    result["by_motion"] = {}
    shots = [s for r in runs for s in r["exit_samples"]]
    result["other_contacts"] = sum(s["other_contact"] for s in shots)
    for m in sorted(set(s["motion_value"] for s in shots)):
        subset = [s for s in shots if s["motion_value"] == m]
        hits = [s for s in subset if s["hit"]]
        damage = [s["hp_drop"] for s in hits if s["hp_drop"] is not None]
        result["by_motion"][str(m)] = dict(
            releases=len(subset), hits=len(hits), linked=len(damage), hp=sum(damage),
            mean=round(sum(damage)/len(damage), 1) if damage else None,
            median=median(damage) if damage else None,
            parts=dict(Counter(str(s["part"]) for s in hits)))
    damage = [s["hp_drop"] for s in shots if s["hp_drop"] is not None]
    result["median_hit"] = median(damage) if damage else None
    result["shots_per_minute"] = round(60*len(shots)/result["seconds"], 3)
    return result


def native_checks(folder):
    """Compare the fixed-raw contact fixtures independently of hunt AI and RNG."""
    tests = []
    for profile, image in (("precision", BUILDS["Precision"]), ("power", POWER)):
        report = json.loads((folder/profile/"validation.json").read_text())
        require(report["status"] == "passed" and report["nso_sha256"] == image and
                report["native_instructions_executed"], "Unverified native profile")
        require(len(report["slides"]) == 2 and all(any(
            t.startswith(slide["main_slide"].removeprefix("0x")+":") and "144-tick lock" in t
            for t in report["tests"]) for slide in report["slides"]), "Missing lock test")
        first, second = report["slides"]
        require(first["main_slide"] != second["main_slide"] and
                first["greatbow_contacts"] == second["greatbow_contacts"], "Relocation discrepancy")
        tests.append(first["greatbow_contacts"])
    results = []
    for before, after in zip(*tests, strict=True):
        before, after = before.copy(), after.copy()
        a, b = before.pop("power_per_contact"), after.pop("power_per_contact")
        require(before == after, "Different native fixture")
        require(b > a if before["style"] == 0 else b == a, "Unexpected power change")
        results.append(dict(**before, control=a, trial=b))
    require(any(r["style"] == 0 for r in results), "No Guild contacts tested")
    return results


def collect(base, folder):
    runs, groups, exclusions = [], {}, []
    for root, power, name in ((base, False, "Range"), (folder, True, "Power")):
        current = []
        for quest, area, tag, weapon, stage in json.loads((root/"cohort.json").read_text()):
            require((quest, area, weapon, stage) == (1002, 0, 26, 22), "Unexpected setup")
            run = inspect(root/f"great_26_3_{tag}-1002-1.json", power)
            require(not run["ammo"]["nonpreferred_first_stack"], "Unexpected coating")
            current.append(run)
        included = {r["tag"] for r in current}
        require(len(current) == len(included) == 6, "Incomplete cohort")
        for path in sorted(root.glob("great_26_3_*-1.json")):
            if path.stem in included:
                continue
            if (power and not path.stat().st_size and
                    "No space left on device" in path.with_suffix(".txt").read_text(errors="replace")):
                exclusions.append(dict(tag=path.stem, end="capture_disk_full"))
                continue
            d = json.loads(path.read_text())
            if d["end"] in ("preparation", "approach") and not d["rows"][-1][4][0]:
                exclusions.append(dict(tag=path.stem, end=d["end"]))
            else:
                rejected = inspect(path, power)
                require(rejected["ammo"]["nonpreferred_first_stack"], "Unexplained exclusion")
                exclusions.append(dict(tag=path.stem, end=rejected["outcome"], ammo=rejected["ammo"]))
        groups[name] = describe(current)
        runs.extend(current)
    require(all(r["policies"] == runs[0]["policies"] for r in runs), "Changed input policy")
    for failure in sorted(folder.glob("great_26_3_*/failed")):
        home = failure.parent
        require(not home.with_suffix(".json").exists() and
                "unrecognized Greatbow build" in (home/"log.txt").read_text(errors="replace") and
                not home.with_suffix(".now").exists(), "Unexplained startup failure")
        exclusions.append(dict(tag=home.name, end="feedback_not_loaded"))
    return dict(controller=CONTROLLER, recorder=RECORDER, native=native_checks(folder),
                builds=[BUILDS["Precision"], POWER], feedback=[FEEDBACK, POWER_FEEDBACK],
                groups=groups, runs=runs, exclusions=exclusions)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("baseline", "folder", "output"):
        parser.add_argument(field, type=Path)
    args = parser.parse_args()
    report = collect(args.baseline, args.folder)
    args.output.write_bytes((json.dumps(report, indent=2)+"\n").encode())
    print(json.dumps(report["groups"], indent=2))
