"""Compare Greatbow v0.9.0 to the previous threat hunter and archived peers."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from statistics import median

from audit_greatbow_emergency90 import IMAGE as PREVIOUS, breakdown
from audit_greatbow_field90 import QUEST_IDS, summarize
from audit_greatbow_full import outcome_checks
from audit_greatbow_precision import contact_counts
from audit_greatbow_roster import QUESTS, require
from audit_greatbow_threat90 import POLICY, RECORDER, trial

IMAGE = "0ed9539259e97083e4bf3bb8dfdbb0b9f098c9b5d894869a5da7e4b4457f3d0d"
FEEDBACK = "fff749bb33bc8fa34d2a543f3454bc77864e25c7fa12be0169405c33e2605f4e"


def check_power(before, after):
    """Each fixture has a fixed effective attack and timing. Round once then split Pierce."""
    require(len(before) == len(after) == 24, "Incomplete damage fixtures")
    for n, (old, new) in enumerate(zip(before, after)):
        require({**old, "power_per_contact": new["power_per_contact"]} == new, "Changed fixture")
        motion = 190 if n < 21 else (200, 235, 195)[n-21]
        for row, percent in ((old, 100), (new, 125)):
            power = (row["raw"]*motion*percent + 5000)//10000
            if n in (10, 20):
                power = (power+1)//3
            require(row["power_per_contact"] == power, f"Unexpected power for {row['name']}")


def verify_build(folder, fixtures):
    report = json.loads((folder/"final90"/"validation.json").read_text())
    require(report["status"] == "passed" and report["native_instructions_executed"]
            and report["nso_sha256"] == IMAGE and len(report["slides"]) == 2
            and len({s["main_slide"] for s in report["slides"]}) == 2, "Unvalidated build")
    for slide in report["slides"]:
        checks = [t for t in report["tests"] if t.startswith(slide["main_slide"][2:]+":")]
        for case in ("v0.9.0 +10 affinity, 125% arrow power, 384-unit strafe",
                     "90-tick lock", "last 30 ticks of draw armor", "emergency release boundaries"):
            require(any(case in t for t in checks), "Missing "+case)
        check_power(fixtures, slide["greatbow_contacts"])
    return report["slides"][0]["greatbow_contacts"]


def read_run(folder, quest, repeat):
    return trial(folder, quest, repeat, profile="Final90", image=IMAGE, feedback=FEEDBACK, affinity=90)


def combat_summary(runs):
    result = breakdown(runs)
    shots = [s for r in runs for s in r["launches"]]
    moves = [s["strafe"] for s in shots if s.get("strafe")]
    result["strafe"] = dict(requests=len(moves), confirmed=sum(m["lateral"] >= 40 for m in moves),
                             median=round(median(m["lateral"] for m in moves), 1) if moves else None,
                             wrong_way=sum(m["opposite"] >= 40 for m in moves))
    result["unrequested_early"] = sum(s["early"] and not s["requested_early"] for s in shots)
    # A gap after an observed hit cannot erase the hit. A partial interval
    # without observed loss cannot establish that the hunter escaped.
    result["recovery"] = dict(observed_loss=sum(s["lost"] > 0 for s in shots),
                              no_loss=sum(s["complete"] and not s["lost"] for s in shots),
                              unknown=sum(not s["complete"] and not s["lost"] for s in shots))
    return result


def missing_poses(rows):
    observed = {r[4][1] for r in rows if r[2] == 4 and r[31]}
    return sorted(set(range(1, rows[-1][4][1]+1))-observed)


def supplemental(path, data, missing):
    """Keep full-hunt HP and shot totals when a pose was not captured."""
    rows = data["rows"]
    require(data["recorder"] == RECORDER and data["threat_hash"] == POLICY and
            data["setup"]["build"] == IMAGE and data["setup"]["feedback"] == FEEDBACK and
            data["attack"][:2] == [99,90] and data["end"] in ("third_faint", "target_zero"),
            "Unexpected supplemental capture")
    log = path.with_suffix(".log").read_text(errors="replace")
    counts, _ = contact_counts(log.partition("[vk] quest photo requested")[0], data["actor"])
    require(len(counts) == rows[-1][4][1] and sum(counts) == rows[-1][4][2], "Bad shot count")
    health = outcome_checks(data, log)
    return dict(tag=path.stem, reason="missing recovery pose", missing=missing, health=health,
                max_gap=round(max(b[0]-a[0] for a,b in zip(rows, rows[1:])), 3),
                quest=data["quest"], outcome=data["end"], seconds=health["seconds"],
                net_hp=rows[0][6]-rows[-1][6], hits=sum(n > 0 for n in counts),
                plants=rows[-1][4][0], launches=len(counts))


def collect(folder, docs):
    old = json.loads((docs/"Greatbow threat release.json").read_text())
    peers = json.loads((docs/"Greatbow field strafe.json").read_text())
    baseline = json.loads((docs/"Greatbow emergency release.json").read_text())
    require(old["build"] == baseline["build"] == PREVIOUS and old["policy"] == POLICY
            and old["recorder"] == RECORDER, "Wrong baseline")
    contacts = verify_build(folder, baseline["native_contacts"])
    require(sha256((folder/"threat90.py").read_bytes()).hexdigest() == RECORDER and
            sha256(Path(__file__).with_name("greatbow_threat90.py").read_bytes()).hexdigest() == POLICY,
            "Unexpected hunter")
    runs, excluded = [], []
    for path in sorted(folder.glob("great_*-1.json")):
        data = json.loads(path.read_text())
        q = data["quest"]
        require(q in QUEST_IDS and data["tag"] == path.stem, "Wrong quest")
        if data["end"] == "preparation":
            require(data["recorder"] == RECORDER and data["threat_hash"] == POLICY and
                    data["setup"]["build"] == IMAGE and data["setup"]["feedback"] == FEEDBACK and
                    all(r[8] == 0 and r[4][0] == 0 for r in data["rows"]), "Attempt left camp")
            excluded.append(dict(tag=path.stem, reason=data["end"], seconds=data["elapsed"]))
            continue
        missing = missing_poses(data["rows"])
        if missing:
            excluded.append(supplemental(path, data, missing))
            continue
        run = read_run(folder, q, path.stem.split("-")[0][-2])
        prior = next(r for r in old["runs"] if r["quest"] == q)
        require(run["tag"] == path.stem and run["attack"] == [99, 90] and prior["attack"] == [99, 80]
                and all(run[k] == prior[k] for k in ("slots", "controller", "policies", "style")),
                "Different equipment or tactics")
        runs.append(run)
    roster = [r for r in peers["runs"] if r["kind"] in (9, 11, 17)]
    for batch, kinds in ((runs, (26,)), (old["runs"], (26,)), (roster, (9, 11, 17))):
        require(Counter((r["quest"], r["kind"]) for r in batch) ==
                Counter({(q,k): 2 for q in QUEST_IDS for k in kinds}), "Incomplete comparison")
        require(all(r["style"] == 0 and r["policies"] == runs[0]["policies"] for r in batch),
                "Different shared tactics")
    groups = {}
    for q in (*QUEST_IDS, None):
        key = QUESTS[q][0] if q else "Combined"
        def select(batch):
            return [r for r in batch if not q or r["quest"] == q]
        table = {"v0.9.0": combat_summary(select(runs)), "Previous": combat_summary(select(old["runs"]))}
        for kind in (17, 11, 9):
            group = [r for r in select(roster) if r["kind"] == kind]
            table[group[0]["weapon"]] = summarize(group)
        groups[key] = table
    # A dropped pose invalidates strafe timing, not independently logged
    # monster HP. Keep the first two combat attempts per quest for damage.
    health_runs = runs + [e for e in excluded if "health" in e]
    primary = []
    for q in QUEST_IDS:
        pair = sorted((r for r in health_runs if r["quest"] == q), key=lambda r: r["tag"])[:2]
        primary.extend(pair)
    for q in (*QUEST_IDS, None):
        sample = [r for r in primary if not q or r["quest"] == q]
        seconds = sum(r["health"]["seconds"] for r in sample)
        net = sum(r["net_hp"] for r in sample)
        gross = sum(r["health"]["damage"] for r in sample)
        groups[QUESTS[q][0] if q else "Combined"]["first_attempts"] = dict(
            tags=[r["tag"] for r in sample], seconds=round(seconds, 3),
            net_hp=net, gross_hp=gross, net_per_min=round(60*net/seconds, 2),
            gross_per_min=round(60*gross/seconds, 2),
            median_net_rate=round(median(60*r["net_hp"]/r["health"]["seconds"] for r in sample), 2))
    return dict(build=IMAGE, feedback=FEEDBACK, controller=POLICY, recorder=RECORDER,
                previous=PREVIOUS, peer_build=peers["build"], native_contacts=contacts,
                groups=groups, runs=runs, excluded=excluded)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("folder", "docs", "output"):
        parser.add_argument(field, type=Path)
    args = parser.parse_args()
    result = collect(args.folder, args.docs)
    args.output.write_bytes((json.dumps(result, indent=2)+"\n").encode())
    print(json.dumps(result["groups"]["Combined"]["v0.9.0"], indent=2))
