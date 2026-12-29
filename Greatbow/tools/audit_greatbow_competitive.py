"""One Guild audit on Village 206. Never combine the different native profiles."""
import argparse
from collections import Counter
import json
from pathlib import Path

from audit_greatbow_full import aggregate, inspect
from audit_greatbow_guard import IMAGES
from audit_greatbow_roster import require

# code, native class, level, native profile, displayed attack, affinity
ARMS = {
    "revised": ("great", 26, 2, "precision", 76, 80),
    "original": ("great", 26, 2, "control", 76, 80),
    "bow": ("bow", 17, 4, "control", 120, 0),
    "hbg": ("hbg", 11, 4, "control", 120, 0),
    "gs": ("gs", 7, 4, "control", 110, 0),
}
RECORDER = "59d1e5a6a248c3273897774185be02386e689ea32305761d8e2a57e5d7642475"


def tag(arm, rep):
    prefix, kind, level, mode, _, _ = ARMS[arm]
    return f"{prefix}_{kind}_{level}_New{mode.title()}Audit{rep}0-206-1"


def committed(rows):
    # Record the current release at recovery. A miss preserves old contact data.
    shots = {}
    for row in rows:
        require(row[28] == 0, "Unexpected armor proc in a Guild comparison")
        if row[2] == 4 and row[4][1] and row[29]:
            shots.setdefault(row[4][1], row[29][0])
    return dict(Counter(map(str, shots.values())))


def pursuit_stall(rows):
    """Longest out-of-area interval confined to 50 cm of its first sample."""
    start = None
    longest = 0
    for r in rows:
        if not r[5] or r[8] == r[9]:
            start = None
            continue
        if (start is None or start[8] != r[8] or
                sum((x-y)**2 for x, y in zip(start[10][:3], r[10][:3])) > 50**2):
            start = r
        longest = max(longest, r[0] - start[0])
    return round(longest, 3)


def shared_area(rows):
    """Count elapsed time and net damage only while alive beside the target.

    Use the start of each interval, retaining the incoming hit that causes a cart.
    Load screens and time following a cart are excluded from this secondary rate.
    """
    seconds = 0
    net = 0
    for a, b in zip(rows, rows[1:]):
        if a[5] > 0 and a[8] == a[9] and a[8] != 0:
            seconds += b[0] - a[0]
            net += a[6] - b[6]
    return dict(seconds=round(seconds, 3), net=net)


def measure(path, arm, rep):
    _, kind, _, profile, attack, affinity = ARMS[arm]
    require(path.stem == tag(arm, rep), "Unexpected trial identity")
    result = inspect(path, expected_build=IMAGES[profile])
    require(result["kind"] == kind and result["style"] == "Guild" and
            (result["attack"], result["affinity"]) == (attack, affinity),
            "Different equipment, style or stats")
    require(result["recorder"] == RECORDER, "Changed recorder")
    rows = json.loads(path.read_text())["rows"]
    stall = pursuit_stall(rows)
    require(stall < 90, "Prolonged navigation failure")
    result.update(arm=arm, repeat=rep, longest_stall_s=stall, together=shared_area(rows))
    if kind == 26:
        result.pop("last_motion_samples", None)
        result["motions"] = committed(rows)
        result["unsampled"] = rows[-1][4][1] - sum(result["motions"].values())
        require(result["unsampled"] >= 0, "Invalid release counter")
    if "ammo" in result:
        ammo = result["ammo"]
        result["target_contacts"] = ammo["contacts"] + ammo["unmatched"]
    return result


def summarize(group):
    result = aggregate(group)
    seconds = sum(r["health"]["seconds"] for r in group)
    shared_seconds = sum(r["together"]["seconds"] for r in group)
    shared_net = sum(r["together"]["net"] for r in group)
    result["together_seconds"] = round(shared_seconds, 2)
    result["together_hp_per_min"] = round(60*shared_net/shared_seconds, 1) if shared_seconds else None
    result["starting_hp"] = [r["health"]["hp_start"] for r in group]
    result["gross_hp"] = sum(r["health"]["damage"] for r in group)
    result["incoming_per_min"] = round(60 * result["hunter_hp_lost"] / seconds, 1)
    result["gross_per_min"] = round(60 * result["gross_hp"] / seconds, 1)
    if "ammo" in group[0]:
        for key in ("releases", "sampled_releases", "preferred_samples", "hit_releases", "unmatched"):
            result[key] = sum(r["ammo"][key] for r in group)
        result["target_contacts"] = sum(r["target_contacts"] for r in group)
    if "draws" in group[0]:
        for key in ("starts", "reaction_interruptions", "unresolved"):
            result[key] = sum(r["draws"][key] for r in group)
        result["motions"] = dict(sum((Counter(r["motions"]) for r in group), Counter()))
        result["unsampled"] = sum(r["unsampled"] for r in group)
    return result


def same_hp(group_a, group_b):
    # Each common health roll receives equal weight. Retain every run in each cell.
    def by_hp(runs):
        return {hp: [r for r in runs if r["health"]["hp_start"] == hp]
                for hp in {r["health"]["hp_start"] for r in runs}}

    def rate(cases):
        return 60 * sum(r["net_hp"] for r in cases) / sum(r["health"]["seconds"] for r in cases)

    left, right = by_hp(group_a), by_hp(group_b)
    common = sorted(left.keys() & right.keys())
    if not common:
        return None
    return dict(hp=common, revised_n=sum(len(left[k]) for k in common),
                peer_n=sum(len(right[k]) for k in common),
                revised_rate=round(sum(rate(left[k]) for k in common)/len(common), 1),
                peer_rate=round(sum(rate(right[k]) for k in common)/len(common), 1))


def collect(folder):
    cohort = json.loads((folder/"cohort.json").read_text())
    groups = {a: [] for a in ARMS}
    seen = set()
    for quest, area, group, kind, stage in cohort:
        require((quest, area, stage) == (206, 5, 1), "Wrong quest or map")
        paths = list(folder.glob(f"*_{kind}_*_{group}-206-1.json"))
        require(len(paths) == 1, f"Missing or duplicate capture for {kind} {group}")
        stem = paths[0].stem
        rep = group[-2]
        arms = [a for a in ARMS if tag(a, rep) == stem]
        require(rep.isupper() and len(arms) == 1 and stem not in seen, "Invalid trial tag")
        seen.add(stem)
        groups[arms[0]].append(measure(paths[0], arms[0], rep))
    require(all(len(group) == 3 for group in groups.values()), "Unbalanced cohort")
    exclusions = []
    for path in sorted(folder.glob("*Audit*0-206-1.json")):
        if path.stem in seen:
            continue
        data = json.loads(path.read_text())
        stall = pursuit_stall(data["rows"])
        require(stall >= 90, "Unexplained excluded hunt")
        exclusions.append(dict(tag=path.stem, end=data["end"], stationary_s=stall,
                               hp_start=data["hp"], hp_end=data["rows"][-1][6]))
    runs = [r for group in groups.values() for r in group]
    require(all(r["policy"] == runs[0]["policy"] for r in runs), "Different control policies")
    return dict(builds={k: IMAGES[k] for k in ("control", "precision")},
                groups={name: summarize(group) for name, group in groups.items()},
                same_start_hp={k: same_hp(groups["revised"], g) for k, g in groups.items()
                               if k != "revised"}, runs=runs, exclusions=exclusions)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    report = collect(args.folder)
    args.output.write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8")
    print(json.dumps(report["groups"], indent=2))
