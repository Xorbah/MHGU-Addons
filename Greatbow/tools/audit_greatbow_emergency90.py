"""Verify alternate R releases against the previous Guild draw-armor cohort."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from statistics import median

from audit_greatbow_armor90 import IMAGE as CONTROL, armor_events, group
from audit_greatbow_exit import trace
from audit_greatbow_precision import contact_counts
from audit_greatbow_field90 import QUEST_IDS, inspect
from audit_greatbow_roster import QUESTS, require

IMAGE = "d9477d3cd3a8fa973389a6090bfd0adb5e32529ba50bc1e773f491809838835f"
FEEDBACK = "ea11f8b08fdf2d0ee2aae6b7684ed83cf80a5066a51865238b2398f72d7f3ab6"
RECORDER = "af26a58584a0e96f3b41e687e4defa56c091f5a13a1f7d2dd7fef744a6a3bd51"


def annotate(run, data):
    """Separate observed native releases from intentions and interrupted draws."""
    starts, ready, records, requests = {}, {}, {}, {}
    for t, draw, marker in data["emergencies"]:
        require(39 <= marker < 120 and draw not in requests, "Invalid emergency input")
        requests[draw] = t
    arts = {b[4][0] for a,b in zip(data["rows"], data["rows"][1:])
            if any(sum(b[29][i:i+3]) > sum(a[29][i:i+3]) for i in (0,3))}
    for row in data["rows"]:
        t, _, phase, _, (draw, shot, *_) = row[:5]
        if phase == 1:
            starts.setdefault(draw, t)
        if phase == 3:
            ready.setdefault(draw, t)
        if phase == 4 and row[31]:
            records.setdefault(shot, (draw, row[31]))
    run["requests"] = data["emergencies"]
    for s in run["launches"]:
        number = s["shot"]
        require(number in records, "Missing launch pose")
        draw, release = records[number]
        require(draw == s["draw"], "Launch assigned to wrong draw")
        emergency = release[0] == 95
        if emergency:
            require(release == [95, 32, 0] and draw not in ready and draw not in arts,
                    "Invalid emergency shot")
        s.update(release=release, early=emergency, requested_early=draw in requests,
                 kind="art" if draw in arts else "emergency" if emergency else "full",
                 elapsed=round(s["at"]-starts[draw], 3) if draw in starts else None)
    # The generic timer also accepts recovery as evidence of reaching full
    # draw. Only an observed ready pose can establish it in this experiment.
    run["timing"] = dict(ready=[round(t-starts[d], 3) for d,t in ready.items() if d in starts],
                         launched=[s["elapsed"] for s in run["launches"] if s["elapsed"] is not None])


def trial(folder, q, repeat, *, recorder=RECORDER, profile="Emergency90", image=IMAGE,
          feedback=FEEDBACK, affinity=80):
    path = folder/f"great_26_3_NewField{profile}Cue{repeat}0-{q}-1.json"
    run = inspect(path, q, 26, repeat, image=image, feedback=feedback, recorder=recorder, armor=True,
                  affinity=affinity)
    data = json.loads(path.read_text())
    rows = data["rows"]
    require(run["max_root_drift"] == 0 and run["settled_tip"] <= .1, "Draw lock changed")
    run["armor"] = armor_events(rows, run["launches"])
    run["max_draw_gap"] = round(max((b[0]-a[0] for a,b in zip(rows, rows[1:])
                                     if a[2] in (1, 2, 3)), default=0), 3)
    annotate(run, data)
    return run


def breakdown(runs):
    result = group(runs)
    result["requests"] = sum(len(r["requests"]) for r in runs)
    for name in ("emergency", "full", "art"):
        shots = [s for r in runs for s in r["launches"] if s["kind"] == name]
        times = [s["elapsed"] for s in shots if s["elapsed"] is not None]
        result[name] = dict(shots=len(shots), hits=sum(s["hit"] for s in shots),
                            requested=sum(s["requested_early"] for s in shots),
                            hurt_within_two_seconds=sum(s["lost"] > 0 for s in shots if s["complete"]),
                            complete_samples=sum(s["complete"] for s in shots),
                            motions=dict(Counter(str(s["release"][0]) for s in shots)),
                            hp_drops=[s["hp_drop"] for s in shots if s["hp_drop"] is not None],
                            median_seconds=round(median(times), 3) if times else None)
    return result


def interrupted(path):
    """Keep verified launches, excluding crashed games from hunt rates."""
    data = json.loads(path.read_text())
    log = path.with_suffix(".log").read_text(errors="replace")
    require(data["end"] == "error" and "FATAL: vkQueueSubmit" in log and "[exit] code 20" in log,
            "Unexpected incomplete capture")
    require(data["recorder"] == RECORDER and data["setup"]["feedback"] == FEEDBACK
            and data["setup"]["build"] == IMAGE and data["tag"] == path.stem
            and data["style"] == 0 and "[dummy]" not in log and "[control] emact" not in log,
            "Unverified partial hunt")
    counts, _ = contact_counts(log, data["actor"])
    rows = data["rows"]
    require(len(counts) == rows[-1][4][1] and sum(counts) == rows[-1][4][2],
            "Unverified partial launches")
    run = dict(tag=path.stem, quest=data["quest"], end="Vulkan device lost",
               launches=trace(rows, counts, data["events"], []))
    annotate(run, data)
    return run


def collect(folder, previous):
    old = json.loads(previous.read_text())
    report = json.loads((folder/"emergency90"/"validation.json").read_text())
    require(old["build"] == CONTROL and report["status"] == "passed" and report["native_instructions_executed"]
            and report["nso_sha256"] == IMAGE and len({s["main_slide"] for s in report["slides"]}) == 2,
            "Unexpected build or missing relocation")
    for slide in report["slides"]:
        checks = [t for t in report["tests"] if t.startswith(slide["main_slide"][2:]+":")]
        for case in ("emergency release boundaries", "last 30 ticks of draw armor",
                     "90-tick lock", "post-launch strafe, both sides"):
            require(any(case in t for t in checks), "Missing check for "+case)
        require(len(slide["greatbow_contacts"]) == 24 and
                slide["greatbow_contacts"] == old["native_contacts"], "Damage changed")
    require(sha256((folder/"emergency90.py").read_bytes()).hexdigest() == RECORDER, "Changed recorder")
    runs = [trial(folder, q, "A" if q == 910 else "B") for q in QUEST_IDS]
    partial = [interrupted(folder/f"great_26_3_NewFieldEmergency90CueA0-{q}-1.json") for q in (807,1006)]
    require({p.stem for p in folder.glob("*-1.json")} == {r["tag"] for r in runs+partial}, "Unaccounted hunt")
    for r in runs:
        prior = next(p for p in old["runs"] if p["quest"] == r["quest"])
        require(all(r[k] == prior[k] for k in ("attack", "slots", "controller", "policies", "style")),
                "Hunter configuration changed")
    groups = {}
    for q in (*QUEST_IDS, None):
        key = QUESTS[q][0] if q else "Combined"
        groups[key] = dict(before=old["groups"][key]["armor"],
                           current=breakdown([r for r in runs if not q or r["quest"] == q]))
    return dict(build=IMAGE, feedback=FEEDBACK, control=CONTROL, recorder=RECORDER,
                native_contacts=old["native_contacts"], groups=groups, runs=runs, partial=partial)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("folder", "previous", "output"):
        parser.add_argument(field, type=Path)
    args = parser.parse_args()
    result = collect(args.folder, args.previous)
    args.output.write_bytes((json.dumps(result, indent=2)+"\n").encode())
    print(json.dumps(result["groups"]["Combined"]["current"], indent=2))
