"""Audit the High Rank Diablos single-variable Guild trials."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re

from audit_greatbow_competitive import pursuit_stall
from audit_greatbow_guard import IMPACTS, guard_events
from audit_greatbow_handling import measure_guild
from audit_greatbow_roster import require
from audit_greatbow_survival import rates

BUILDS = {
    "Precision": "390f0096ae65093c29bd706a8b31124846bade208214712b5005dc9c12ace03c",
    "Guard185": "ab533b3416bc70022bb901c9686362ee22c389f53099825e178f58c24e19d4c7",
    "Steadfast": "6c4c63ce60f1c74b40fe149e7679dd61c3f39e9e3b40f167411045777fdd9e15",
    "Pivot": "d66d9a38e2860514628196fbf8781f9d0dc2aa61ee09b8b23dd75b2e12c84de6",
    "Recovery25": "aac21349068e713211ee9a47860026bbc28f8cecfd1faa516a6831b25ab4dfa8",
}
STEADY_FEEDBACK = "59ac30041f181b3af028622e67226a9bb0061bf14cfa611ec61037331c02ff9a"
GUARD_FEEDBACK = "c45ae064bc7c7d48d783fc37559503845da6f62a6876c2a3be9ec12417e81bd2"
FEEDBACK = "8ea0600079994d4badc5fa073ff1f14243db3fbca48471fcf16d5c48d0efea55"


def heavy_braces(rows, contacts):
    """Only credit a release and its contacts on the plant that earned the block."""
    events = {}
    for a, b in zip(rows, rows[1:]):
        draw, shot = b[4][:2]
        delta = b[19][0] - a[19][0]
        require(delta in (0, 1), "Lost Perfect Brace event")
        if delta and b[19][5] == 25:
            require(0 <= b[19][2] < 15 and draw not in events, "Bad heavy Brace timing")
            events[draw] = dict(draw=draw, at=b[0], frame=b[19][2], hp=b[5],
                                released=False, hit=False)
        if draw in events and shot > a[4][1]:
            require(shot == a[4][1]+1 and shot <= len(contacts), "Unknown guarded release")
            events[draw].update(released=True, hit=bool(contacts[shot - 1]))
    return list(events.values())


def interrupted_draws(rows):
    """Classify only sampled stops. The next reaction cannot prove a saved hit."""
    spans = {}
    for i, row in enumerate(rows):
        if row[2] in (1, 2, 3) and row[4][0]:
            spans.setdefault(row[4][0], []).append(i)
    events = []
    for draw, indices in spans.items():
        first, last = indices[0], indices[-1]
        if last + 1 == len(rows):
            continue
        before = rows[max(0, first - 1)]
        a, b = rows[last:last + 2]
        group, reaction = b[1]
        if (draw != b[4][0] or b[4][1] != rows[first][4][1] or b[2] or
                (group not in (64, 256) and b[5])):
            continue
        if not b[5] or group == 256:
            reason = "faint"
        elif a[2] != 2:
            reason = "plant" if a[2] == 1 else "hold"
        elif reaction not in IMPACTS:
            reason = "other_pull"
        elif sum(b[29][:3]) > sum(before[29][:3]):
            reason = "art"
        elif b[32] > before[32]:
            reason = "already_guarded"
        elif b[19][0] > before[19][0]:
            reason = "after_perfect"
        else:
            reason = "guard_candidate"
        starts = [rows[i][0] for i in indices if i and rows[i][14][6] > rows[i-1][14][6]]
        lead = round(b[0] - starts[-1], 3) if starts else None
        events.append(dict(draw=draw, stop=reason, phase=a[2], tick=a[3], brace_lead_s=lead,
                           action=b[1], monster_motion=a[18], hp=b[5]))
    return events


def inspect(path, *, require_power=True):
    match = re.fullmatch(r"great_26_3_NewField(Precision|Pivot|Recovery25|Guard185|Steadfast)CueSplit([A-Z])0-1002-1",
                         path.stem)
    require(match, "Unexpected Diablos recording")
    arm, rep = match.groups()
    feedback = {"Guard185": GUARD_FEEDBACK, "Steadfast": STEADY_FEEDBACK}.get(arm, FEEDBACK)
    r, rows = measure_guild(path, arm, rep, 1002, BUILDS[arm], feedback, require_power)
    r["guards"] = guard_events(rows, counter=32, contacts=r["contacts_by_release"])
    r["heavy"] = heavy_braces(rows, r["contacts_by_release"])
    require(not r["heavy"] or arm == "Steadfast", "Unexpected knockdown block")
    events = interrupted_draws(rows)
    require(len(events) == r["draws"]["reaction_interruptions"], "Interruption mismatch")
    r.update(events=events, stops=dict(Counter(e["stop"] for e in events)))
    return r


def summarize(runs):
    out = rates(runs)
    for key in ("stops", "shot_values", "recovery_ticks"):
        out[key] = dict(sum((Counter(r[key]) for r in runs), Counter()))
    for key in ("observed_pulls", "pivoted"):
        out[key] = sum(r[key] for r in runs)
    for key in ("max_root_drift", "max_tip_drift"):
        out[key] = max(r[key] for r in runs)
    guards = [g for r in runs for g in r["guards"]]
    out.update(guards=len(guards), guarded_releases=sum(g["released"] for g in guards),
               guarded_hits=sum(g.get("hit", False) for g in guards))
    heavy = [e for r in runs for e in r["heavy"]]
    out.update(heavy_blocks=len(heavy), heavy_releases=sum(e["released"] for e in heavy),
               heavy_hits=sum(e["hit"] for e in heavy))
    out["unresolved"] = sum(r["draws"]["unresolved"] for r in runs)
    out["release_pct"] = round(100 * out["releases"] / out["starts"], 1) if out["starts"] else None
    out["hit_pct"] = round(100 * out["hits"] / out["releases"], 1) if out["releases"] else None
    return out


CLOSE_RECORDER = "8a791c08172e5281d5214cae004480a1323527e0287d643384268689df0e2d02"


def close_trials(folder):
    """Keep the deliberately different close-range policy outside the comparison."""
    runs, excluded = [], []
    for path in sorted(folder.glob("great_26_3_NewFieldSteadfastCueClose*-1002-1.json")):
        d = json.loads(path.read_text())
        if d["end"] in ("preparation", "approach"):
            excluded.append(dict(tag=path.stem, end=d["end"]))
            continue
        rep = path.stem.split("CueClose")[1].split("0-")[0]
        r, rows = measure_guild(path, "Steadfast", rep, 1002, BUILDS["Steadfast"],
                                STEADY_FEEDBACK, False, recorder=CLOSE_RECORDER)
        r["heavy"] = heavy_braces(rows, r["contacts_by_release"])
        r["events"] = interrupted_draws(rows)
        runs.append(r)
    require(runs, "Missing close-range trials")
    return dict(recorder=CLOSE_RECORDER, runs=runs, exclusions=excluded)


def collect(folder):
    runs = []
    for quest, area, group, kind, stage in json.loads((folder/"cohort.json").read_text()):
        require((quest, area, kind, stage) == (1002, 0, 26, 22), "Wrong quest or loadout")
        runs.append(inspect(folder/f"great_26_3_{group}-1002-1.json"))
    tags = {r["tag"] for r in runs}
    require(len(tags) == len(runs), "Duplicate trial")
    require(Counter(r["arm"] for r in runs) == Counter({a: 6 for a in BUILDS}), "Incomplete cohort")
    require(all(r["policies"] == runs[0]["policies"] for r in runs), "Changed input policy")
    excluded = []
    for path in sorted(folder.glob("great_26_3_*-1.json")):
        if path.stem in tags:
            continue
        d = json.loads(path.read_text())
        stall = pursuit_stall(d["rows"])
        if stall >= 90 or d["end"] in ("preparation", "approach", "zone", "unload"):
            excluded.append(dict(tag=path.stem, end=d["end"], stall=stall))
        else:
            other = inspect(path, require_power=False)
            require(other["ammo"]["nonpreferred_first_stack"], "Unexplained exclusion")
            excluded.append(dict(tag=path.stem, end=d["end"], reason="wrong coating",
                                 net_hp=other["net_hp"], ammo=other["ammo"]))
    groups = {arm: summarize([r for r in runs if r["arm"] == arm]) for arm in BUILDS}
    return dict(builds=BUILDS, feedback=FEEDBACK, guard_feedback=GUARD_FEEDBACK,
                steady_feedback=STEADY_FEEDBACK, groups=groups, runs=runs, exclusions=excluded)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--close", type=Path, help="Separate close-range diagnostic recordings")
    args = parser.parse_args()
    report = collect(args.folder)
    if args.close:
        report["diagnostics"] = close_trials(args.close)
    args.output.write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8")
    print(json.dumps(report["groups"], indent=2))
