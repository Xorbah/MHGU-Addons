"""Audit the Greatbow controller comparison and separate knockdown probes.

Usage: python tools/audit_greatbow_punish.py verified punish --output report.json
Pass the archived revised Brace captures and the new recorder directory.
"""
import argparse
import json
from pathlib import Path

from audit_greatbow_brace import BUILDS
from audit_greatbow_hunts import health, plants, planted_pose, projectiles
from audit_greatbow_roster import QUESTS, require, validate, verify_coating_policy
from greatbow_punish import DOWN, IMPACT, RECOVERY, ROARS

PRESSURE = ("New", "NewBase")
WAIT = ("NewWait1", "NewWait2")
FIELD = PRESSURE + WAIT


def confirmed_downs(rows, quest):
    """Continuous sampled episodes. An area change or gap breaks confirmation."""
    down = DOWN.get(quest, ())
    spans = []
    for i, row in enumerate(rows):
        motion = tuple(row[18])
        if motion not in down or not row[8] or row[8] != row[9] or not row[5]:
            continue
        if (spans and spans[-1][1] == i-1 and row[0] - rows[i-1][0] <= .45
                and row[18] == rows[i-1][18]):
            spans[-1][1] = i
        else:
            spans.append([i, i])
    return spans


def trace(rows, quest, decisions, shots, *, cues=None, record_expired=False):
    """Link decisions to new plants, then match releases and target contacts.

    The telemetry counter can include other actors. Only use its clock if
    native target logs account for every contact and hit release.
    """
    spans = confirmed_downs(rows, quest)
    events = []
    pending = list(decisions)
    active = last_shot = None
    for i, (a, b) in enumerate(zip(rows, rows[1:]), 1):
        if b[4][0] > a[4][0]:
            start = b[0]
            choice = None
            while pending and pending[0]["at"] <= start:
                choice = pending.pop(0)
            if choice and start - choice["at"] > 1:
                choice = None
            active = dict(plant=start, reason=choice["reason"] if choice else "unmatched",
                          release=None, contact=None, hit_while_down=False)
            if choice:
                active.update(cue=choice["source"], input=choice["at"], since=choice["since"],
                              motion_at_input=choice["motion"], distance_cm=choice["distance"],
                              height_cm=choice["height"])
                if choice["reason"] == "knockdown":
                    span = next(((lo, hi) for lo, hi in spans if lo <= i <= hi
                                 and abs(rows[lo][0] - choice["since"]) <= .1
                                 and rows[lo][18] == choice["source"]), None)
                    require(choice["at"] - choice["since"] >= .079, "Unconfirmed knockdown")
                    if span is None and record_expired:
                        # A real input can arrive after recovery. Preserve the plant
                        # in the trial total but never credit a down or hit for it.
                        require(any(rows[lo][18] == choice["source"]
                                    and rows[lo][0] == choice["since"]
                                    and choice["at"] <= rows[hi][0] + .1 and hi < i
                                    for lo, hi in spans), "Missing knockdown at input")
                        active["reason"] = "expired knockdown"
                    else:
                        require(span is not None, "Plant outside confirmed knockdown")
                        active["down_last_seen"] = rows[span[1]][0]
                elif cues and (quest, tuple(choice["source"])) in cues:
                    require(choice["reason"] == cues[quest, tuple(choice["source"])][0],
                            "Incorrect matchup cue")
                elif choice["reason"] != "lure":
                    group, move = choice["source"]
                    require(group == 7 and move in RECOVERY[quest]
                            and choice["reason"] in ("after attack", "follow-through"),
                            "Unknown attack cue")
            events.append(active)
        if b[4][1] > a[4][1]:
            require(active is not None, "Release without plant")
            active["release"] = b[0]
            active["release_motion"] = b[18]
            last_shot, active = active, None
        if b[4][2] > a[4][2] and last_shot and last_shot["contact"] is None:
            last_shot["contact"] = b[0]
    require(len(events) == rows[-1][4][0] and sum(e["release"] is not None for e in events)
            == rows[-1][4][1] == shots["release_actions"], "Incomplete draw or release trace")
    require(not shots["unattributed_contacts"] and rows[-1][4][2] == shots["contacts"]
            and sum(e["contact"] is not None for e in events) == shots["hit_releases"],
            "Counter and native target contacts disagree")
    for e in events:
        if e["contact"] is not None and "down_last_seen" in e:
            e["hit_while_down"] = e["contact"] <= e["down_last_seen"]
    return events, [[rows[a][0], rows[b][0]] for a, b in spans]


def probe_rows(d, log, policy, rathian):
    """Independent checks for the 120 s Maccao probe and triggered Rathian test."""
    cfg, rows = d["setup"], d["rows"]
    q, species, area, stage, duration = (807, 1, 2, 24, 90) if rathian else (206, 85, 5, 1, 120)
    require((d["quest"], d["species"], cfg["area"], cfg["stage"], cfg["duration"]) ==
            (q, species, area, stage, duration) and cfg["quest"] == q, "Wrong probe")
    require(cfg["policy"] == policy and cfg["ammo"] == [208, 50] and d["style"] == 0
            and cfg["armor"] == [1067, 6] and d["gear"] == [90, 1]
            and d["live_armor"] == [[161+i, 1067] for i in range(5)]
            and d["worn_slots"] == [0, 14, 15, 16, 17, 18, 65535], "Probe gear mismatch")
    require(d["end"] == "limit" and d["inputs"] and 0 <= d["met"] <= .5
            and rows[0][8:10] == [area, area] and rows[0][5:7] == [100, d["hp"]]
            and duration-1 <= rows[-1][0]-rows[0][0] <= duration+1
            and all(a[0] <= b[0] and 0 < b[6] <= d["hp"] for a, b in zip(rows, rows[1:]))
            and len({tuple(r[18]) for r in rows}) > 1, "Invalid probe interval")
    require(all(s in log for s in ("[gb-link] callbacks=1", "[gb-pivot] attach=1",
                                   f"quest_prep quest {q} "))
            and not any(s in log for s in ("[dummy] holding", "[dummy] summoned",
                                            "declined to start", "unrecognized Greatbow")), "Probe control mismatch")
    return rows


def verify_choices(d, *, cues=None):
    """Cross-check the decision record against motion transitions and R inputs."""
    q = d["quest"]
    pulls = [t for t, *cmd in d["inputs"] if "R 45 10" in cmd]
    require(pulls == [c["at"] for c in d["decisions"]], "Input and decision disagree")
    for c in d["decisions"]:
        source, motion = tuple(c["source"]), tuple(c["motion"])
        segment = [r for r in d["rows"] if c["since"] <= r[0] <= c["at"]]
        require(segment and segment[0][0] == c["since"] and tuple(segment[0][18]) == source
                and tuple(segment[-1][18]) == motion
                and all(r[8] == r[9] != 0 and r[5] for r in segment)
                and all(b[0]-a[0] <= .451 for a, b in zip(segment, segment[1:])),
                "Opening not supported by continuous observation")
        age = c["at"] - c["since"]
        if c["reason"] == "lure":
            require(q == 206 and c is d["decisions"][0] and source == motion == (0, 1),
                    "Invalid setup shot")
        elif cues and (q, source) in cues:
            reason, first, last = cues[q, source]
            require(c["reason"] == reason and first-.001 <= age <= last+.001
                    and all(tuple(r[18]) == source for r in segment), "Invalid matchup cue")
        elif c["reason"] == "knockdown":
            require(source == motion and motion in DOWN.get(q, ())
                    and .079 <= age <= (5.301 if q == 206 else 1.701)
                    and all(tuple(r[18]) == source for r in segment), "Invalid down cue")
        else:
            require(source[0] == 7 and source[1] in RECOVERY[q], "Unsupported attack")
            change = next((i for i, r in enumerate(segment) if tuple(r[18]) != source), None)
            if c["reason"] == "follow-through":
                require(change is None and age >= RECOVERY[q][source[1]]-.001,
                        "Early follow-through")
            else:
                require(c["reason"] == "after attack" and change is not None
                        and (motion[0] in (1, 2) or (q == 206 and motion == (0, 1)))
                        and (q, motion) not in ROARS
                        and all(tuple(r[18]) == motion for r in segment[change:])
                        and segment[change][0]-c["since"] >= IMPACT[q][source[1]]-.001
                        and c["at"]-segment[change][0] <= (2.901 if q == 206 else 1.201),
                        "Expired attack or intervening combo")


def read_run(path, group, *, cues=None):
    d = json.loads(path.read_text(encoding="utf-8"))
    log = path.with_suffix(".log").read_text(errors="replace")
    cfg, quest = d["setup"], d["quest"]
    trip_probe = group in ("NewDown", "NewDown2", "NewReference1", "NewReference2",
                           "NewClose1", "NewClose2")
    controlled = group == "NewTiming" or trip_probe
    command = "emact 10 175 5" if trip_probe else "emact 10 83 5"
    require(not trip_probe or quest == 206, "Wrong trip test species")
    require(bool(d.get("end_only")) == (group == "NewEnd"), "Attack-end policy mismatch")
    policy = "pressure-1" if group in PRESSURE else "punish-1"
    if cues is not None:
        policy = "matchups-1"
        require(d.get("matchup_sha256"), "Missing matchup policy")
    require(path.stem == d["tag"] == f"great_26_3_{group}-{quest}-1", "Wrong capture tag")
    require(cfg["build"] == BUILDS["revised"] and cfg["gear"] == [26, 1, 3]
            and cfg["ranges"]["26"] == 1450 and d["attack"] == [84, 80, 0, 0, 0, 0, 0, 0],
            "Different combat module, range or attack stats")
    verify_coating_policy(d, True)
    requests = [c for _, *cmd in d["inputs"] for c in cmd if c.startswith("emact")]
    require(bool(d.get("controlled")) == bool(requests) == controlled
            and ("[em] emact " in log or "[control] emact" in log) == controlled
            and all(c == command for c in requests), "Unexpected monster command")
    rows = (probe_rows(d, log, policy, group == "NewTiming") if controlled or quest == 206
            else validate(d, log, False, policy=policy))
    shots = projectiles(log, 26, d["actor"])
    choices = d.get("decisions", [])
    events, downs = trace(rows, quest, choices, shots, cues=cues, record_expired=trip_probe)
    if group not in PRESSURE:
        verify_choices(d, cues=cues)
        require(d["punish_sha256"] and len({c["since"] for c in choices}) == len(choices),
                "Missing controller or reused opening")
        require(all(e["reason"] != "unmatched" for e in events)
                and (quest == 206 or not any(c["reason"] == "lure" for c in choices)),
                "Plant without an opening")
    if group == "NewEnd":
        require(all(c["reason"] in ("after attack", "knockdown") for c in choices),
                "Early input in attack-end trial")
    if group in PRESSURE:
        for event in events:
            event["reason"] = "pressure"
    poses = planted_pose(log)
    extra = (dict(matchup_sha256=d["matchup_sha256"], close_range=bool(d.get("close_range")))
             if cues is not None else {})
    if trip_probe or cues is not None:
        # A gap breaks proof of uninterrupted contact but is not a new trip.
        extra["down_entries"] = sum(tuple(b[18]) in DOWN.get(quest, ())
                                    and b[18] != a[18] and b[8] == b[9] != 0
                                    for a, b in zip(rows, rows[1:]))
    return dict(**extra, group=group, quest=quest, target="Great Maccao" if quest == 206 else QUESTS[quest][0],
                controller=policy, field_sha256=d["controller_sha256"],
                punish_sha256=d.get("punish_sha256"), controlled=controlled,
                requests=len(requests), downs=downs, choices=len(choices),
                events=events, health=health(rows), draws=plants(rows), shots=shots,
                poses=poses, braces=rows[-1][14][6], blocks=rows[-1][14][7])


def check_grid(runs, expected):
    require(len(runs) == len(expected) and {(r["group"], r["quest"]) for r in runs} == expected,
            "Missing, unexpected or duplicate trial")


def totals(runs):
    return dict(trials=len(runs), plants=sum(r["draws"]["starts"] for r in runs),
                interrupted=sum(r["draws"]["reaction_interruptions"] for r in runs),
                unresolved=sum(r["draws"]["unresolved"] for r in runs),
                releases=sum(r["shots"]["release_actions"] for r in runs),
                hits=sum(r["shots"]["hit_releases"] for r in runs),
                zero_hits=sum(r["shots"]["hit_releases"] == 0 for r in runs),
                target_hp_lost=sum(r["health"]["damage"] for r in runs),
                hunter_hp_lost=sum(r["health"]["hunter_lost"] for r in runs),
                faints=sum(r["health"]["faints"] for r in runs))


def collect(prior, current):
    groups = (*FIELD, "NewTrip1", "NewTrip2", "NewTrip3", "NewTiming", "NewEnd")
    runs = [read_run(p, g) for g in groups
            for p in sorted((prior if g == "New" else current).glob(f"great_26_3_{g}-*.json"))]
    field = [r for r in runs if r["quest"] in QUESTS and r["group"] in FIELD]
    strict = [r for r in runs if r["group"] == "NewEnd"]
    probes = [r for r in runs if r["quest"] == 206 or r["controlled"]]
    check_grid(strict, {("NewEnd", q) for q in QUESTS})
    check_grid(field, {(g, q) for g in FIELD for q in QUESTS})
    check_grid(probes, {("NewBase", 206), ("NewTrip1", 206), ("NewTrip2", 206),
                        ("NewTrip3", 206), ("NewTiming", 807)})
    require(len({r["field_sha256"] for r in runs}) == 1
            and len({r["punish_sha256"] for r in runs if r["group"] not in PRESSURE}) == 1,
            "Controller changed during comparison")
    return dict(build=BUILDS["revised"], pressure=totals([r for r in field if r["group"] in PRESSURE]),
                deliberate=totals([r for r in field if r["group"] in WAIT]),
                end_only=totals(strict), field=field, strict=strict, probes=probes)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prior", type=Path)
    parser.add_argument("current", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    report = collect(args.prior, args.current)
    args.output.write_bytes((json.dumps(report, indent=2, allow_nan=False) + "\n").encode())
