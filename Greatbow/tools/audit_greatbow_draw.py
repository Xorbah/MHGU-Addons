"""Compare the same Guild test hunter at 144 and 108 ticks against HR Diablos."""
import argparse
import json
from pathlib import Path
from statistics import median

from audit_greatbow_escape import inspect as escape_run, metrics as escape_metrics
from audit_greatbow_range import DRAW108, DRAW108_FEEDBACK, POWER, POWER_FEEDBACK
from audit_greatbow_roster import require
from audit_greatbow_tempo import compare
from greatbow_escape_recorder import CONTROLLER, RECORDER


def native_checks(control, trial):
    fixtures = []
    for path, image, ticks in ((control, POWER, 144), (trial, DRAW108, 108)):
        report = json.loads(path.read_text())
        require(report["status"] == "passed" and report["native_instructions_executed"]
                and report["nso_sha256"] == image, "Unverified draw build")
        slides = report["slides"]
        require(len(slides) == 2 and len({s["main_slide"] for s in slides}) == 2,
                "Missing relocation")
        for slide in slides:
            prefix = slide["main_slide"].removeprefix("0x")+":"
            require(any(t.startswith(prefix) and f"{ticks}-tick lock" in t for t in report["tests"]),
                    "Missing draw boundary test")
            fixtures.append(slide["greatbow_contacts"])
    require(len(fixtures[0]) == 24 and all(f == fixtures[0] for f in fixtures),
            "Changed native damage fixtures")
    return fixtures[0]


def timings(rows, shorter):
    """First plant observation through ready/launch, measured on the recorder clock."""
    starts, ready, launches = {}, {}, {}
    for row in rows:
        t, action, phase, tick, counts = row[:5]
        draw = counts[0]
        if phase == 1:
            starts.setdefault(draw, t)
        if phase == 2 and action == [16, 2] and shorter:
            require(tick % 10 in (0, 2, 4, 6, 7, 8, 9), "Unexpected draw timeline")
        if draw not in starts:
            continue
        if phase in (3, 4):
            ready.setdefault(draw, round(t-starts[draw], 3))
        if phase == 4:
            launches.setdefault(draw, round(t-starts[draw], 3))
    return dict(ready=list(ready.values()), launched=list(launches.values()))


def inspect(path, shorter, *, release108=False, evade108=False):
    run = escape_run(path, True, shorter=shorter, release108=release108, evade108=evade108)
    run["timing"] = timings(json.loads(path.read_text())["rows"], shorter)
    return run


def metrics(runs):
    group = escape_metrics(runs)
    group["timing"] = {}
    for field in ("ready", "launched"):
        values = [v for run in runs for v in run["timing"][field]]
        group["timing"][field] = dict(samples=len(values), median=median(values) if values else None)
    return group


def collect(base, folder, power_validation):
    native = native_checks(power_validation, folder/"draw108"/"validation.json")
    report = compare(base, folder, "Escape", "Draw108", inspect, metrics,
                     dict(controller=CONTROLLER, recorder=RECORDER))
    report["build"] = dict(Escape=POWER, Draw108=DRAW108)
    report["feedback"] = dict(Escape=POWER_FEEDBACK, Draw108=DRAW108_FEEDBACK)
    report["native_contacts"] = native
    for run in report["runs"]:
        run["arm"] = "Draw108" if run["profile"] == "draw108" else "Escape"
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("baseline", "folder", "power_validation", "output"):
        parser.add_argument(field, type=Path)
    args = parser.parse_args()
    report = collect(args.baseline, args.folder, args.power_validation)
    args.output.write_bytes((json.dumps(report, indent=2)+"\n").encode())
    print(json.dumps(report["groups"], indent=2))
