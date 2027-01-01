"""Verify the private High Rank field recordings and export anonymous results."""
import argparse
from collections import Counter
import json
from pathlib import Path
from statistics import median

from audit_greatbow_brace import BUILDS
from audit_greatbow_full import STYLE_EVENTS, outcome, ranged
from audit_greatbow_hunts import planted_pose, plants
from audit_greatbow_roster import require
from greatbow_full_hunt import STYLES
from greatbow_high_rank import art_slots
from greatbow_roster_tactics import GUNNERS, NAMES


QUESTS = {807: ("Rathian", 1, 2, 24), 1002: ("Diablos", 7, 7, 22), 1006: ("Rajang", 23, 7, 22)}
BASELINE = (0, 1, 3)
PEERS = tuple(k for k in NAMES if k != 26)
CAPS = {0: 0, 1: 250, 2: 420, 73: 800, 76: 850, 79: 750}


def roster():
    for quest in QUESTS:
        for style in range(6):
            yield quest, 26, style, "field-1"
        for style in BASELINE:
            yield quest, 26, style, "control-1"
        for kind in PEERS:
            yield quest, kind, 0, "field-1"


def validate(d, log, *, camp_slots=None, expected_build=BUILDS["revised"], field90=False, expected_affinity=80):
    cfg = d["setup"]
    quest, style = d["quest"], d["style"]
    kind, family, level = cfg["gear"]
    enhanced = cfg["policy"] == "field-1"
    if field90:
        from audit_greatbow_roster import QUESTS as FIELD_QUESTS
        require(quest in (807, 910, 1006) and kind in (9, 11, 17, 26)
                and enhanced and style == 0 and camp_slots is not None, "Unknown strafe trial")
        name, species, area, stage = FIELD_QUESTS[quest]
    else:
        require((quest, kind, style, cfg["policy"]) in set(roster()), "Unknown trial")
        name, species, area, stage = QUESTS[quest]
    require(cfg["build"] == expected_build and cfg["duration"] == 3100 and
            (cfg["quest"], cfg["area"], cfg["stage"], d["species"]) ==
            (quest, 0 if camp_slots is not None else area, stage, species), "Wrong quest or build")
    require(all(marker in log for marker in ("[gb-link] callbacks=1", "[gb-pivot] attach=1",
                                            f"quest_prep quest {quest} ")) and
            not any(m in log for m in ("[dummy] holding", "[dummy] summoned", "[control] emact",
                                       "[em] emact ", "declined to start", "unrecognized Greatbow")),
            "Unexpected setup or controlled monster")
    armor = 447 if kind in GUNNERS else 446
    if kind == 12:
        require("msport: HUD: Magnet Spike layout" in log and
                "msport: state action 16/" in log and "motion 5209" in log, "Missing Magnet Spike assets")
    if kind == 25:
        require("body bank verified" in log and "Petrified Tonfa private hit resources active" in log,
                "Missing Tonfa resources")
    require(style == cfg["style"] and family == 1 and level == (3 if kind in (25, 26) else 7) and
            d["gear"] == [kind+32*(level-1), family] and cfg["armor"] == [armor, 4] and
            d["live_armor"] == [[96+i, armor] for i in range(1, 6)] and
            d["worn_slots"] == [0, 14, 15, 16, 17, 18, 65535], "Live equipment mismatch")
    require(cfg["ammo"] == {26: [208, 50], 17: [209, 50], 11: [101, 99],
                              13: [101, 99]}.get(kind, [0, 0]),
            "Wrong starting ammunition")
    if kind == 26:
        require(d["attack"][:2] == [99, expected_affinity], "Unexpected Greatbow attack or affinity")
    slots = list(art_slots(style)) if enhanced and kind == 26 else [0]*3
    if camp_slots is not None:
        slots = list(camp_slots)
    require(d["slots"] == cfg["arts"] == slots and d["meters"][:3] == [0]*3 and
            d["meters"][3:] == [CAPS[s] for s in slots], "Art loadout or initial meter mismatch")
    return name, kind, area


def ability_events(rows, style):
    """Keep the local timeline for checked Arts and counters, without game addresses."""
    events = []
    for a, b in zip(rows, rows[1:]):
        if a[29][:9] != b[29][:9]:
            events.append([b[0], "art", b[29][:9], b[6], b[28][:3]])
        if style in (3, 5) and a[25][8 if style == 3 else 11] < b[25][8 if style == 3 else 11]:
            events.append([b[0], "counter", b[4][1], b[6]])
        if events and a[6] > b[6] and b[0] - events[-1][0] <= .5:
            events.append([b[0], "nearby HP drop", a[6] - b[6], b[27]])
    return events


def inspect(path):
    d = json.loads(path.read_text(encoding="utf-8"))
    log = path.with_suffix(".log").read_text(errors="replace")
    name, kind, area = validate(d, log)
    require(path.stem == d["tag"], "Inconsistent capture name")
    rows = d["rows"]
    h = outcome(d, log, start_area=area)
    return trial_metrics(d, log, name, kind, h)


def trial_metrics(d, log, name, kind, h):
    rows = d["rows"]
    last = rows[-1]
    style = d["style"]
    ammo = (ranged(kind, rows, log.partition("[vk] quest photo requested")[0], d["actor"],
                   power_slot=int(kind == 17))
            if kind in GUNNERS else None)
    low = sum(b[0]-a[0] for a, b in zip(rows, rows[1:]) if a[8] == a[9] and 0 < a[5] < 35)
    recovery = sum(a[5] > 0 and b[5]-a[5] >= 20 and
                   [1, 85] in (a[1], b[1]) for a, b in zip(rows, rows[1:]))
    result = dict(tag=d["tag"], quest=d["quest"], monster=name, policy=d["setup"]["policy"],
                  style=style, style_name=STYLES[style], kind=kind, weapon=NAMES[kind],
                  outcome=d["end"], health=h, net_hp=h["hp_start"]-h["hp_end"],
                  low_hp_in_area_s=round(low, 2), confirmed_drinks=recovery, ammo=ammo,
                  attack=d["attack"][:2], slots=d["slots"], start_meters=d["meters"],
                  peak_meters=[max(r[28][i] for r in rows) for i in range(3)],
                  last_meters=last[28], controller=d.get("field_sha256"), recorder=d["recorder"],
                  max_sample_gap=round(max(b[0]-a[0] for a, b in zip(rows, rows[1:])), 3))
    if kind == 26:
        result["style_events"] = {label: last[25][i] for i, label in STYLE_EVENTS[style].items()}
        result["technique_inputs"] = dict(Counter(e[1] for e in d.get("events", [])))
        result["lead_samples"] = d.get("leads", 0)
        result["draws"] = plants(rows)
        result["art_started"] = last[29][:3]
        result["counter_windows"] = [e for e in d.get("events", []) if e[1] in
                                     ("opportunity", "replant", "evade counter", "counter input")]
        result["art_inputs"] = [e for e in d.get("events", []) if e[1] == "art input"]
        result["ability_events"] = ability_events(rows, style)
        result["art_released"] = last[29][3:6]
        result["art_contacts"] = last[29][6:9]
        result["delayed_bursts"] = last[29][9]
        result["blocks"] = last[14][7]
        poses = planted_pose(log)
        result["pose_count"] = len(poses)
        result["boot_cm"] = max((p["boots_cm"] for p in poses), default=None)
        result["tip_cm"] = max((p["tip_cm"] for p in poses), default=None)
        require(all(a >= b for a, b in zip(result["art_started"], result["art_released"])),
                "Art release without activation")
        if not any(d["slots"]):
            require(not any(last[29][:9]), "Unexpected Art in control")
    return result


def summarize(runs):
    seconds = sum(r["health"]["seconds"] for r in runs)
    net = sum(r["net_hp"] for r in runs)
    gross = sum(r["health"]["damage"] for r in runs)
    return dict(hunts=len(runs), clears=sum(r["outcome"] == "target_zero" for r in runs),
                seconds=round(seconds, 2), net_hp=net, gross_hp=gross,
                net_per_min=round(60*net/seconds, 1), gross_per_min=round(60*gross/seconds, 1),
                median_duration=round(median(r["health"]["seconds"] for r in runs), 2),
                faints=sum(r["health"]["faints"] for r in runs),
                low_hp_s=round(sum(r["low_hp_in_area_s"] for r in runs), 2),
                drinks=sum(r["confirmed_drinks"] for r in runs),
                starts=sum(r.get("draws", {}).get("starts", 0) for r in runs),
                releases=sum(r["ammo"]["releases"] for r in runs if r["ammo"]),
                hits=sum(r["ammo"]["hit_releases"] for r in runs if r["ammo"]),
                art_starts=sum(sum(r.get("art_started", [])) for r in runs),
                art_releases=sum(sum(r.get("art_released", [])) for r in runs),
                art_contacts=sum(sum(r.get("art_contacts", [])) for r in runs))


def verify_grid(runs):
    require(len({r["tag"] for r in runs}) == len(runs), "Reused capture")
    require(Counter((r["quest"], r["kind"], r["style"], r["policy"]) for r in runs) ==
            Counter(roster()), "Missing or repeated condition")
    versions = {r["controller"] for r in runs if r["policy"] == "field-1"}
    require(len(versions) == 1 and None not in versions, "Changed field controller")


def collect(folder):
    runs, counter = [], []
    for quest, area, group, kind, stage in json.loads((folder/"cohort.json").read_text()):
        paths = list(folder.glob(f"*_{kind}_*_{group}-{quest}-1.json"))
        require(len(paths) == 1, f"Missing capture for {quest} {group} {kind}")
        r = inspect(paths[0])
        require((r["quest"], r["kind"], r["style"], *QUESTS[quest][2:]) ==
                (quest, kind, int(group[-1]), area, stage), "Wrong schedule cell")
        if "Counter" in group:
            r["counter_sha256"] = json.loads(paths[0].read_text())["counter_sha256"]
            counter.append(r)
        else:
            runs.append(r)
    verify_grid(runs)
    require(Counter((r["quest"], r["style"], r["kind"]) for r in counter) ==
            Counter((q, 3, 26) for q in QUESTS) and len({r["counter_sha256"] for r in counter}) == 1,
            "Invalid Adept follow-up")
    seen = {r["tag"] for r in runs+counter}
    excluded = []
    for p in sorted(folder.glob("*-1.json")):
        if p.stem not in seen:
            d = json.loads(p.read_text())
            excluded.append(dict(tag=p.stem, outcome=d["end"], elapsed=d["elapsed"],
                                 hp_start=d["hp"], hp_end=d["rows"][-1][6] if d["rows"] else None))
    gb = [r for r in runs if r["kind"] == 26 and r["policy"] == "field-1"]
    groups = {"counter_trial": counter,
              "peers": [r for r in runs if r["kind"] != 26],
              "other_ranged": [r for r in runs if r["kind"] in GUNNERS-{26}],
              "previous": [r for r in runs if r["policy"] == "control-1"],
              "matched": [r for r in gb if r["style"] in BASELINE], "all_styles": gb}
    groups.update({name: [r for r in gb if r["style_name"] == name] for name in STYLES})
    groups.update({NAMES[k]: [r for r in runs if r["kind"] == k] for k in PEERS})
    groups.update({name: [r for r in gb if r["monster"] == name] for name, *_ in QUESTS.values()})
    return dict(build=BUILDS["revised"], groups={k: summarize(rs) for k, rs in groups.items()},
                trials=runs, counter_trial=counter, excluded=excluded)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("captures", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.write_bytes((json.dumps(collect(args.captures), indent=2, allow_nan=False)+"\n").encode())
