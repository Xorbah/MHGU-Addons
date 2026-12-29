"""Compare matched Aerial/Alchemy hunts. Player attempts are always separate."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re

from audit_greatbow_brace import BUILDS
from audit_greatbow_full import outcome_checks
from audit_greatbow_high_rank import QUESTS, summarize, validate
from audit_greatbow_prepared import inspect, vaults, window
from audit_greatbow_roster import require
from greatbow_prepared import loadout
from greatbow_followup import FollowupHunter


def player_result(d, log):
    """Validate the passive recorder and quest outcome, never infer who held the pad."""
    require(d.get("recorder") == "passive-v1" and d["setup"].get("source") == "player"
            and d.get("inputs") == [] and not d.get("events") and not d.get("policy_hash")
            and not re.search(r"\[control\] (?:STICK_|[A-Z]+ \d+ at frame)", log),
            "Input automation or missing passive recording")
    style = d["style"]
    require(d["quest"] == 807 and style in (2, 4) and d["setup"]["gear"][0] == 26,
            "Wrong reference loadout")
    validate(d, log, camp_slots=loadout(26, style))
    rows = d["rows"]
    require(len(rows) > 1 and rows[0][8] == 0 and rows[0][6] == d["hp"], "Missing camp start")
    first = next((r for r in rows if r[8] and r[8] == r[9]), None)
    require(first is not None, "No engagement")
    h = outcome_checks(d, log)
    prepared = first[5] == 150 and any(r[8] == 0 and r[5] == 150 and r[7] == r[13] == 900
                                       for r in rows if r[0] < first[0])
    return dict(verified=True, source="passive", style="Aerial" if style == 2 else "Alchemy",
                outcome=d["end"], matched_start=prepared, seconds=h["seconds"],
                faints=h["faints"], gross_hp=h["damage"], net_hp=h["hp_start"]-h["hp_end"],
                first_90=window(rows, first), releases=rows[-1][4][1],
                powered_contacts=sum(v.get("motion") == 200 for v in vaults(rows)),
                support_activations=rows[-1][25][14])


def support_events(rows):
    """Never count a load as a support activation or carry it past another draw."""
    result = []
    current = None
    for a, b in zip(rows, rows[1:]):
        if current and (not b[5] or a[4][0] != b[4][0] or b[8] != b[9]):
            current = None
        if b[25][13] > a[25][13]:
            current = dict(draw=b[4][0], load=b[0], tick=b[3])
            result.append(current)
        if current is None:
            continue
        if b[4][1] > a[4][1]:
            current["release"] = b[0]
            current["lead_s"] = round(b[0]-current["load"], 3)
        if b[25][14] > a[25][14] and "release" in current:
            current["activation"] = b[0]
            current = None
        elif b[1][0] >= 64 and "release" not in current:
            current = None
    return result


def metrics(trials):
    s = summarize(trials)
    s.update(opening_hp=sum(r["first_90"]["net_hp"] for r in trials),
             opening_windows=sum(r["first_90"]["complete"] for r in trials))
    if trials[0]["style"] == 2:
        chains = [v for r in trials for v in r["vaults"]]
        # Use the same broad association as the previous report, plus a
        # separate timing check. A normal draw can follow a late landing.
        timely = [v for v in chains if "plant" in v and v["plant"]-v["landing"] <= 1.5]
        s.update(timely_plants=len(timely),
                 fast_releases=sum("release" in v and v["release"]-v["plant"] < 3 for v in timely))
        s.update(vaults=len(chains), landings=sum("landing" in v for v in chains),
                 replants=sum("plant" in v for v in chains),
                 followups=sum("release" in v for v in chains),
                 powered_contacts=sum(v.get("motion") == 200 for v in chains),
                 with_hp_drop=sum(v.get("motion") == 200 and "nearby_hp_drop" in v for v in chains))
    else:
        for k in ("brewed", "loaded", "support_activations", "refunds"):
            s[k] = sum(r["style_events"][k] for r in trials)
    return s


def verify(trials):
    require(Counter((r["quest"], r["style"], r["repeat"]) for r in trials) ==
            Counter((q, s, t) for q in QUESTS for s in (2, 4) for t in "AB"),
            "Missing or repeated style, target or attempt")
    require(len({r["tag"] for r in trials}) == 12 and
            len({(r["controller"], r["recorder"]) for r in trials}) == 1,
            "Duplicate recording or changed test code")
    require(all(r["kind"] == 26 and r["prepared_hp"] == 150 and r["hp_at_meeting"] == 150
                and r["prepared_stamina"] == 900 for r in trials), "Unmatched gear or preparation")


def replay_loads(recording):
    """Apply the late line check to old loads, freezing movement and input history."""
    rows = recording["rows"]
    results = []
    for event in support_events(rows):
        draw = event["draw"]
        hunter = FollowupHunter(recording["quest"], 4)
        eligible = False
        for b in rows:
            if b[4][0] != draw or b[0] < event["load"] or b[2] != 2:
                continue
            x, y, z, mx, my, mz = b[10]
            hunter.observe(b[0], tuple(b[18]), mx, mz, b[8] == b[9] and b[5] > 0)
            hunter.below = hunter.quest == 1002 and (y-my > 325 or tuple(b[18]) in ((6, 0), (0, 7)))
            hunter.sample(mx-x, mz-z, y-my, b[22], False, draw, b[4][1], b[25])
            # The original dose is already loaded in these samples. Reserve
            # it for this check, without simulating the next shot or hunt.
            hunter.loaded, hunter.dose = None, True
            if hunter.technique_input(b[0], 2, b[3], draw, b[4][1], b[25], b[7], hunter.line[0]):
                eligible = True
                break
        results.append(dict(tag=recording["tag"], draw=draw, eligible=eligible,
                            released="release" in event, activated="activation" in event,
                            lead_s=event.get("lead_s")))
    return results


def collect(folder, baseline, old_captures=None):
    previous = json.loads(baseline.read_text())
    require(previous["build"] == BUILDS["revised"], "Changed combat build")
    before = [r for r in previous["trials"] if r["kind"] == 26]
    verify(before)
    trials = []
    for q, area, group, kind, stage in json.loads((folder/"cohort.json").read_text()):
        require(re.fullmatch(r"NewField(?:Follow|Retry)[AB][24]", group) and area == 0 and kind == 26
                and stage == QUESTS[q][3], "Unknown trial")
        path = folder/f"great_26_3_{group}-{q}-1.json"
        r = inspect(path)
        require((r["quest"], r["style"]) == (q, int(group[-1])), "Launch mismatch")
        r["repeat"] = group[-2]
        if r["style"] == 4:
            r["support"] = support_events(json.loads(path.read_text())["rows"])
        trials.append(r)
    verify(trials)
    scheduled = {r["tag"] for r in trials}
    excluded = []
    for path in sorted(folder.glob("*-1.json")):
        if path.stem in scheduled:
            continue
        d = json.loads(path.read_text())
        require(d["end"] == "preparation" and "met" not in d and d["rows"]
                and not d["faints"] and all(r[8] == 0 and r[4][0] == 0 for r in d["rows"])
                and path.stem.replace("FieldFollow", "FieldRetry") in scheduled,
                "Unscheduled combat or unmatched setup failure")
        excluded.append(dict(tag=path.stem, reason=d["end"], seconds=d["elapsed"]))
    groups = {name: {style: metrics([r for r in batch if r["style_name"] == style])
                     for style in ("Aerial", "Alchemy")}
              for name, batch in (("previous", before), ("revised", trials))}
    report = dict(build=previous["build"], groups=groups, trials=trials, excluded=excluded)
    if old_captures is not None:
        report["replay"] = []
        for r in before:
            if r["style"] == 4:
                source = old_captures/(r["tag"]+".json")
                prior = inspect(source)
                require(all(prior[k] == r[k] for k in ("tag", "controller", "health", "style_events")),
                        "Different baseline recording")
                report["replay"].extend(replay_loads(json.loads(source.read_text())))
        require(len(report["replay"]) == groups["previous"]["Alchemy"]["loaded"],
                "Missed baseline load")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--baseline", type=Path,
                        default=Path(__file__).resolve().parents[1]/"docs/Greatbow prepared hunts.json")
    parser.add_argument("--old-captures", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.write_bytes((json.dumps(collect(args.folder, args.baseline, args.old_captures), indent=2, allow_nan=False)+"\n").encode())
