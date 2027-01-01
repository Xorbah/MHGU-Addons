"""Reconcile matched Guild field trials from a private camp-start recording folder."""
import argparse
from collections import Counter
import json
import re
from pathlib import Path
from statistics import median

from audit_greatbow_balance import releases
from audit_greatbow_competitive import pursuit_stall, shared_area
from audit_greatbow_full import outcome_checks
from audit_greatbow_guard import IMAGES
from audit_greatbow_high_rank import QUESTS, summarize, trial_metrics, validate
from audit_greatbow_prepared import preparation, window
from audit_greatbow_roster import require
from greatbow_precision import PRECISION
from greatbow_cue import START
from greatbow_prepared import loadout

# Profile, weapon class, updated Guild decisions. Both Greatbows use identical inputs
# apart from the separate old-controller group with the revised image.
ARMS = {
    "revised": ("PrecisionCue", 26, True),
    "original": ("ControlCue", 26, True),
    "previous_ai": ("PrecisionLegacy", 26, False),
    "bow": ("Control", 17, False),
    "hbg": ("Control", 11, False),
    "gs": ("Control", 7, False),
}
PILOTS = {"fixed_revised": ("Precision", 26, True), "fixed_original": ("Control", 26, True)}
CUE_RECORDER = "e45c817607139846c58025b4a8b4b7ade3f6a8c19964eaeb7183e212f190e748"
CUE_CONTROLLER = "d40e1cac5350c7daa3ddb75d4a69f6644e98dce7bf03865142c57ac5aca438ce"
PROFILES = {**ARMS, **PILOTS}
MONSTERS = (807, 1006)
RECORDER = "e17b4eb9845ccc68364f0c76cd78925b91e20b039897c09e441831974fb28274"
CONTROLLER = "dbaab7364307445bf58de8892a18531edda35dd48196b58a67118292cd758274"


ACTION = re.compile(r"\[moves\] (\d+) pl (\w+) (do|is) 0010:000 ")
CONTACT = re.compile(r"\[shotpos\] shell \w+ .*target ([\da-fA-F]+), age [\d.]+ ([\d.]+)")


def contact_counts(log, actor):
    """Match contacts to launches, including immediate impacts before 'is'.

    'do' is a request, which can be repeated or rejected. A new projectile at
    age zero between a request and its confirmation on the same/next frame
    belongs to that launch. Never create an extra release from a request.
    """
    shots, pending = [], []
    request = None
    early = 0
    for line in log.splitlines():
        action = ACTION.search(line)
        if action:
            frame, hunter, event = action.groups()
            if event == "do":
                request = (int(frame), hunter)
                continue
            early_hits = 0
            for candidate in pending:
                if candidate[1] == hunter and 0 <= int(frame)-candidate[0] <= 1:
                    early_hits += 1
                else:
                    require(shots, "Contact without launch")
                    shots[-1] += 1
            pending.clear()
            early += early_hits
            shots.append(early_hits)
            request = None
        contact = CONTACT.search(line)
        if contact and int(contact[1], 16) == int(actor, 16):
            if request and float(contact[2]) == 0:
                pending.append(request)
            else:
                require(shots, "Contact without launch")
                shots[-1] += 1
    if pending:
        require(shots, "Unconfirmed launch")
        shots[-1] += len(pending)
    return shots, early


def identity(tag):
    for arm, (prefix, kind, timed) in PROFILES.items():
        name = {26: "great", 17: "bow", 11: "hbg", 7: "gs"}[kind]
        for q in MONSTERS:
            head = f"{name}_{kind}_{3 if kind == 26 else 7}_NewField{prefix}"
            if tag.startswith(head):
                rep = tag[len(head):len(head)+1]
                if rep.isupper() and tag == f"{head}{rep}0-{q}-1":
                    return arm, q, rep
    raise ValueError(f"Unexpected capture name {tag}")


def low_plants(rows, limit):
    # Attribute HP to the start of each observed plant, never to a later hit.
    starts = {}
    launched = set()
    for r in rows:
        draw, number = r[4][:2]
        if draw and r[2] in (1, 2, 3):
            starts.setdefault(draw, (r[5], number))
        if draw in starts and r[2] == 4 and number == starts[draw][1]+1:
            launched.add(draw)
    low = {key for key, (hp, _) in starts.items() if 0 < hp < limit}
    return dict(plants=len(low), released=len(low & launched))


def release_types(rows, value):
    """Filter out Arts and late strain, which can share a precision motion value."""
    arts, late, seen = set(), set(), {}
    for i, r in enumerate(rows):
        draw, n = r[4][:2]
        if i and sum(r[29][:3]) > sum(rows[i-1][29][:3]):
            arts.add(draw)
        if i and sum(r[29][3:6]) > sum(rows[i-1][29][3:6]):
            arts.add(draw)
        if r[2] == 3 and r[3] >= 7:
            late.add(draw)
        if r[2] == 4 and n and r[31]:
            seen.setdefault(n, (draw, r[31][0]))
    ordinary = [(d, m) for d, m in seen.values() if d not in arts]
    return dict(ordinary=len(ordinary), art_samples=len(seen)-len(ordinary),
                precision=sum(m == value and d not in late for d, m in ordinary))


def punish_results(d):
    """Link decisions to a new plant and its own recovery, not an earlier shot."""
    rows = d["rows"]
    records = []
    for e in d["events"]:
        if e[1] != "low HP punish":
            continue
        start = next((r for r in rows if e[0]-.005 <= r[0] <= e[0]+1.2 and r[2] == 1), None)
        fired = bool(start and any(r[2] == 4 and r[4][0] == start[4][0] and
                                  r[4][1] == start[4][1]+1 for r in rows))
        records.append(dict(hp=e[2], reason=e[3], planted=bool(start), fired=fired))
    return records


def inspect(path):
    arm, quest, rep = identity(path.stem)
    prefix, kind, timed = PROFILES[arm]
    build = "precision" if prefix.startswith("Precision") else "control"
    d = json.loads(path.read_text())
    log = path.with_suffix(".log").read_text(errors="replace")
    require(d["tag"] == path.stem and d["quest"] == quest and d["style"] == 0 and
            d["timed"] == timed and d["setup"]["gear"][0] == kind, "Wrong participant")
    require(d["recorder"] in (RECORDER, CUE_RECORDER) and d["precision_hash"] == CONTROLLER, "Changed policy")
    return measure_trial(d, log, arm, rep, build, kind, timed,
                         CUE_RECORDER if timed and arm in ARMS else None)


def measure_trial(d, log, arm, rep, build, kind, timed, progress_recorder, *, expected_image=None, precision_motion=None,
                  allow_guard=False):
    """Shared full-hunt controls for a validated participant and recording."""
    name, _, _ = validate(d, log, camp_slots=loadout(kind, 0), expected_build=expected_image or IMAGES[build])
    first = preparation(d)
    rows = d["rows"]
    if not allow_guard:
        require(all(r[32] == 0 for r in rows), "Unexpected Draw Guard activation")
    stall = pursuit_stall(rows)
    require(stall < 90, "Stalled pursuit")
    r = trial_metrics(d, log, name, kind, outcome_checks(d, log))
    r.update(arm=arm, repeat=rep, profile=build, met=first[0], first_90=window(rows, first),
             together=shared_area(rows), longest_stall_s=stall,
             policies={**d["policies"], "prepared": d["policy_hash"], "field": d["field_sha256"]})
    r["confirmed_drinks"] = sum(a[5] > 0 and b[5]-a[5] >= 20 and a[0] >= first[0]
                                and [1, 85] in (a[1], b[1]) for a, b in zip(rows, rows[1:]))
    if kind == 26:
        ammo = r["ammo"]
        shots, immediate = contact_counts(log.partition("[vk] quest photo requested")[0], d["actor"])
        require(len(shots) == ammo["releases"] == rows[-1][4][1], "Release count mismatch")
        require(sum(shots) == ammo["contacts"] + ammo["unmatched"], "Lost target contact")
        ammo.update(hit_releases=sum(n > 0 for n in shots), contacts=sum(shots), unmatched=0)
        r.update(contacts_by_release=shots, immediate=immediate)
        calls = [x for entry in d["inputs"] for x in entry[1:] if x.startswith("R ")]
        if progress_recorder is not None:
            require(d["recorder"] == progress_recorder and d.get("cue_hash") == CUE_CONTROLLER,
                    "Wrong progress controller")
            from greatbow_release108_recorder import RECORDER as RELEASE_LOOP
            from greatbow_evade108_recorder import RECORDER as EVADE_LOOP
            from greatbow_strafe90_recorder import RECORDER as STRAFE_LOOP
            calibrated = progress_recorder in (RELEASE_LOOP, EVADE_LOOP, STRAFE_LOOP)
            durations = range(5, 15) if calibrated else range(7, 31)
            allowed = {START} | {f"R {frames}" for frames in durations}
            require(all(x in allowed for x in calls), "Unexpected hold command")
        elif timed:
            require(all(x == PRECISION for x in calls), "Wrong R duration")
        motions = Counter()
        for (motion, _), count in releases(rows).items():
            motions[str(motion)] += count
        missing = rows[-1][4][1] - sum(motions.values())
        require(missing >= 0, "Invalid native shot count")
        r.update(motions=dict(motions), unsampled=missing, native_releases=rows[-1][4][1],
                 **release_types(rows, precision_motion or (185 if build == "precision" else 175)),
                 below_35=low_plants(rows, 35), below_85=low_plants(rows, 85),
                 low_choices=punish_results(d),
                 r_inputs=dict(Counter(calls)))
    return r


def aggregate(runs):
    out = summarize(runs)
    together = sum(r["together"]["seconds"] for r in runs)
    net = sum(r["together"]["net"] for r in runs)
    out["same_area_per_min"] = round(60 * net/together, 1) if together else None
    out["under_35_pct"] = round(100 * out["low_hp_s"]/together, 1) if together else None
    out["hp_rolls"] = [r["health"]["hp_start"] for r in runs]
    out["clear_s"] = [r["health"]["seconds"] for r in runs if r["outcome"] == "target_zero"]
    out["loss_per_min"] = round(60 * sum(r["health"]["hunter_lost"] for r in runs)/out["seconds"], 1)
    complete = [r["first_90"]["net_hp"] for r in runs if r["first_90"]["complete"]]
    out["opening_90_n"] = len(complete)
    out["opening_90_median"] = median(complete) if complete else None
    out["nonpreferred_samples"] = sum(r["ammo"]["nonpreferred_first_stack"] for r in runs if r["ammo"])
    if runs[0]["kind"] == 26:
        for key in ("precision", "native_releases", "unsampled", "ordinary", "art_samples"):
            out[key] = sum(r[key] for r in runs)
        for key in ("below_35", "below_85"):
            out[key] = {k: sum(r[key][k] for r in runs) for k in ("plants", "released")}
        out["motions"] = dict(sum((Counter(r["motions"]) for r in runs), Counter()))
        out["interruptions"] = sum(r["draws"]["reaction_interruptions"] for r in runs)
        decisions = [e for r in runs for e in r["low_choices"]]
        out["low_choices"] = len(decisions)
        out["low_planted"] = sum(e["planted"] for e in decisions)
        out["low_fired"] = sum(e["fired"] for e in decisions)
    return out


def summarize_grid(runs):
    require(len(set(r["tag"] for r in runs)) == len(runs), "Reused hunt")
    require(Counter((r["quest"], r["arm"]) for r in runs) ==
            Counter({(q, arm): 3 for q in MONSTERS for arm in ARMS}), "Incomplete comparison")
    require(all(r["policies"] == runs[0]["policies"] for r in runs), "Mixed controller versions")
    return {QUESTS[q][0] if q else "both": {
        arm: aggregate([r for r in runs if (not q or r["quest"] == q) and r["arm"] == arm])
        for arm in ARMS} for q in (*MONSTERS, None)}


def collect(folder):
    cohort = json.loads((folder/"cohort.json").read_text())
    runs = []
    for q, area, group, kind, stage in cohort:
        require(q in MONSTERS and (area, stage) == (0, QUESTS[q][3]), "Wrong map")
        paths = list(folder.glob(f"*_{kind}_*_{group}-{q}-1.json"))
        require(len(paths) == 1, f"Missing or duplicate trial {q} {kind} {group}")
        runs.append(inspect(paths[0]))
    pilots = [r for r in runs if r["arm"] in PILOTS]
    groups = summarize_grid([r for r in runs if r["arm"] in ARMS])
    require(Counter((r["arm"], r["quest"]) for r in pilots) ==
            Counter((a, q) for a in PILOTS for q in MONSTERS), "Missing fixed hold calibration")
    used = {r["tag"] for r in runs}
    excluded = []
    for path in sorted(folder.glob("*_NewField*-1.json")):
        if path.stem in used:
            continue
        d = json.loads(path.read_text())
        stall = pursuit_stall(d["rows"])
        require(stall >= 90 or d["end"] in ("preparation", "approach", "error", "zone", "unload"),
                "Unexplained exclusion")
        excluded.append(dict(tag=path.stem, end=d["end"], stall_s=stall))
    return dict(groups=groups, runs=[r for r in runs if r["arm"] in ARMS],
                calibration=pilots, exclusions=excluded, controller=CONTROLLER,
                cue_controller=CUE_CONTROLLER, cue_recorder=CUE_RECORDER,
                recorder=RECORDER, builds={k: IMAGES[k] for k in ("control", "precision")})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    report = collect(args.folder)
    args.output.write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8")
    print(json.dumps(report["groups"], indent=2))
