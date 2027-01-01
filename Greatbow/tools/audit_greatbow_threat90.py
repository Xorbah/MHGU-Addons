"""Compare the threat policy to the alternating-release camp-start hunts."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

from audit_greatbow_emergency90 import FEEDBACK, IMAGE, breakdown, trial as field_trial
from audit_greatbow_field90 import QUEST_IDS
from audit_greatbow_roster import QUESTS, require
from greatbow_threat90 import assess

RECORDER = "7097b3e901682c41941d7d745c9bbd1b809300d6dc611752236348429132542c"
POLICY = "4fbd7e28102fe66617fb6e1d3c78caabe24ba5a0b478b1452cb17f156f6451e5"


def decisions(run, data):
    """Recheck decisions, including requests interrupted before launch."""
    launches = {s["draw"]: s for s in run["launches"]}
    threats = data["threats"]
    require([[e["at"], e["draw"], e["marker"]] for e in threats] == data["emergencies"],
            "Unexplained input")
    result = []
    for e in threats:
        decision = assess(run["quest"], e["motion"], e["age"], e["marker"], e["hp"],
                          e["distance"], e["inward"], e["across"], e["height"])
        require(decision == (e["reason"], e["eta"]), "Threat decision changed")
        draw = e["draw"]
        require(not any(n == draw and t > e["at"] for t,n,*_ in data["renewals"]),
                "Renewed R after emergency decision")
        shot = launches.get(draw)
        require(not shot or shot["at"] >= e["at"], "Decision after release")
        # Include the controller's R-pulse expiry delay. The normal recovery
        # analysis starts at launch and would miss hits in this interval.
        loss = None
        if shot:
            hp = [e["hp"]] + [r[5] for r in data["rows"] if e["at"] < r[0] <= shot["at"]]
            loss = sum(max(0, a-b) for a,b in zip(hp, hp[1:]))
        result.append(dict(**e, outcome=shot["kind"] if shot else "interrupted",
                           hp_lost_before_launch=loss,
                           delay=round(shot["at"]-e["at"], 3) if shot else None,
                           hit=bool(shot and shot["hit"])))
    return result


def trial(folder, q, repeat="A", **build):
    run = field_trial(folder, q, "Threat"+repeat, recorder=RECORDER, **build)
    data = json.loads((folder/(run["tag"]+".json")).read_text())
    require(data["threat_hash"] == POLICY, "Changed threat controller")
    run["threats"] = decisions(run, data)
    fired = {s["draw"] for s in run["launches"]}
    run["interruptions"] = [
        dict(draw=a[4][0], at=b[0], phase=a[2], marker=a[3], motion=a[18],
             action=b[1], hp_change=b[5]-a[5], sample_gap=round(b[0]-a[0],3))
        for a,b in zip(data["rows"], data["rows"][1:])
        if a[2] in (1,2,3) and b[2] == 0 and a[4][0] not in fired and a[4][1] == b[4][1]]
    return run


def collect(folder, previous):
    old = json.loads(previous.read_text())
    require(old["build"] == IMAGE and old["feedback"] == FEEDBACK, "Different weapon build")
    require(sha256((folder/"threat90.py").read_bytes()).hexdigest() == RECORDER and
            sha256(Path(__file__).with_name("greatbow_threat90.py").read_bytes()).hexdigest() == POLICY,
            "Unexpected controller or recorder")
    runs, excluded = [], []
    for path in sorted(folder.glob("*-1.json")):
        data = json.loads(path.read_text())
        quest = data["quest"]
        require(quest in QUEST_IDS and data["tag"] == path.stem, "Wrong capture")
        if data["end"] == "preparation":
            require(data["recorder"] == RECORDER and data["threat_hash"] == POLICY and
                    data["setup"]["build"] == IMAGE and data["setup"]["feedback"] == FEEDBACK and
                    all(row[8] == 0 and row[4][0] == 0 for row in data["rows"]),
                    "Attempt progressed beyond camp")
            excluded.append(dict(tag=path.stem, reason=data["end"], elapsed=data["elapsed"]))
            continue
        rep = path.stem.split("-")[0][-2]
        run = trial(folder, quest, rep)
        require(run["tag"] == path.stem, "Capture mismatch")
        runs.append(run)
    require(all(sum(r["quest"] == q for r in runs) == 2 for q in QUEST_IDS),
            "Expected two full attempts per monster")
    for run in runs:
        prior = next(p for p in old["runs"] if p["quest"] == run["quest"])
        require(all(run[k] == prior[k] for k in ("attack", "slots", "controller", "policies", "style")),
                "Hunter setup changed")
    groups = {}
    for q in (*QUEST_IDS, None):
        key = QUESTS[q][0] if q else "Combined"
        group = [r for r in runs if not q or r["quest"] == q]
        current = breakdown(group)
        current["unrequested_early"] = current["emergency"]["shots"]-current["emergency"]["requested"]
        groups[key] = dict(alternating=old["groups"][key]["current"], threat=current)
    return dict(build=IMAGE, feedback=FEEDBACK, policy=POLICY, recorder=RECORDER,
                groups=groups, runs=runs, excluded=excluded)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("folder", "previous", "output"):
        parser.add_argument(field, type=Path)
    args = parser.parse_args()
    result = collect(args.folder, args.previous)
    args.output.write_bytes((json.dumps(result, indent=2)+"\n").encode())
    print(json.dumps(result["groups"]["Combined"]["threat"], indent=2))
