"""Read paired 90-second pressure trials from the isolated Greatbow field recorder."""
import argparse
import json
from pathlib import Path

from audit_greatbow_hunts import health, plants, projectiles, planted_pose
from audit_greatbow_roster import QUESTS, require, validate, verify_coating_policy

BUILDS = {
    "original": "797c1f80990c32934b7c651d9214bcd4518f6b0addfac58ffb57107e3569075f",
    "revised": "624294445110040d108b3e915f3649ae3508f4eaff8503e778f9fe465fd785be",
}


def events(rows, revised):
    # Recorder extensions: recovery length, four bytes at BowState+388,
    # Brace state, time left, launch flag. The original slot was one word.
    launches = {}
    buffered = set()
    replants = []
    chained_draws = set()
    for i, r in enumerate(rows):
        if r[2] != 4 or not r[29]:
            continue
        shot = r[4][1]
        if shot not in launches:
            perfect = bool(r[26][1]) if revised else None
            require(r[25] in (24, 32), "Unexpected Guild recovery")
            require(r[25] != 24 or perfect, "Short recovery without a Perfect Brace")
            launches[shot] = dict(number=shot, perfect=perfect, recovery_ticks=r[25],
                                  after_buffer=r[4][0] in chained_draws)
        if revised and r[26][2]:
            buffered.add(shot)
            # Require the buffer to be live immediately before a new plant.
            if i + 1 < len(rows):
                nxt = rows[i + 1]
                if (nxt[2] == 1 and nxt[4][0] == r[4][0] + 1
                        and nxt[0] - r[0] < .25 and nxt[4][1] == shot):
                    replants.append(shot)
                    chained_draws.add(nxt[4][0])
    return dict(launches=list(launches.values()), buffered=sorted(buffered), replants=replants)


def read_trial(path, *, probe=False):
    d = json.loads(path.read_text(encoding="utf-8"))
    log = path.with_suffix(".log").read_text(errors="replace")
    require(d["setup"]["gear"] == [26, 1, 3] and d["attack"][:2] == [84, 80],
            "Different Greatbow loadout")
    version = next((k for k, v in BUILDS.items() if v == d["setup"]["build"]), None)
    require(version is not None, "Unknown build")
    verify_coating_policy(d, True)
    require(d["setup"]["ranges"]["26"] == (2450 if probe else 1450), "Different approach range")
    rows = validate(d, log, False, policy="charge-probe" if probe else "pressure-1")
    require(all(len(r) >= 30 for r in rows), "Missing Brace telemetry")
    h = health(rows)
    draw_stamina = [r[7] for r in rows if r[2] in (1, 2, 3) and r[5]]
    return dict(build=version, quest=d["quest"], target=QUESTS[d["quest"]][0],
                controller=d["controller_sha256"], hp=h, draws=plants(rows),
                shots=projectiles(log, 26, d["actor"]), poses=planted_pose(log),
                minimum_draw_stamina_units=min(draw_stamina, default=None),
                braces=rows[-1][14][6], blocks=rows[-1][14][7],
                perfect=rows[-1][19][0], extra_blocks=rows[-1][19][1],
                taps=sum("R 6" in cmd for cmd in d["inputs"]),
                **events(rows, version == "revised"))


def compare(paths, *, probe=False):
    runs = [read_trial(path, probe=probe) for path in paths]
    quests = (1002, 1006) if probe else QUESTS
    expected = {(q, v) for q in quests for v in BUILDS}
    require(len(runs) == len(expected) and {(h["quest"], h["build"]) for h in runs} == expected,
            "Need exactly one trial for each quest and build")
    require(len({h["controller"] for h in runs}) == 1, "Changed field tactics")
    runs.sort(key=lambda h: (h["quest"], h["build"]))
    return dict(builds=BUILDS, approach_cm=2450 if probe else 1450, runs=runs)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("captures", nargs="+", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--charge-trials", nargs="+", type=Path)
    args = parser.parse_args()
    report = compare(args.captures)
    if args.charge_trials:
        report["charge_trials"] = compare(args.charge_trials, probe=True)
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
