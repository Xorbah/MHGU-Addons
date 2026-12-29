"""Build or verify one Jurassic Frontier stage, starting with Trek 13 to 15.

Place this script, rim_collision.py and rim_scenery.py beside build_stage.py.
Use --wedge to apply the Trek 16 scenery pass to a complete Trek 15 input.
Use --bank for the matched Trek 16 to 17 ground and scenery pass.
The source and output are stage roots containing mods/. A build requires a new
destination. Verification runs the independent producers without writing files.
"""
import argparse
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile

if __name__ == "__main__":
    sys.dont_write_bytecode = True

from build_stage import FLOOR, QUESTS, SCENE, TREK13, check

TREK15 = {
    FLOOR: "34e0a20a4fa773f6b0e646baede11f8effe660d72fd855f0294b89ef36010a24",
    SCENE: "cd54afed4c8af199032f02eb9ec125d9aa63b56316e1a8db7c53c1da5deb4b56",
    **QUESTS,
}
TREK16 = {**TREK15, SCENE: "18fb1c7aeeea251d8344bd8f3ce8b878faa846bf3a655691462b855fc96d83f3"}
TREK17 = {**QUESTS, FLOOR: "39b35c5fd826834b9d9f07ec08c03aa50df9d992fa2bf8e79dd6bd1d8581a5c3",
          SCENE: "ef46ae5b13cf79381e1c7d48dac1b44b92f4e6f2e5545c6c825b6478699e6d80"}
BANK_GEOMETRY = "8420b386510260303350709ced90586a42b7552e8a84e50e0e5e7a2c8b79a71d"
GEOMETRY = "0c507955f43ffd93dfed7891829b056e7200f42b7aa646510d6ecc07de860214"


def _paths(source, output, creating, wedge=False, bank=False):
    # build_stage._paths expects Cedar. Reuse its complete tree check and the
    # exact Trek 13 output pins, without changing the earlier builder's globals.
    if not __debug__:
        raise RuntimeError("Run without -O to enable all geometry checks.")
    if wedge and bank:
        raise ValueError("Select exactly one conversion at a time")
    source, output = Path(source), Path(output)
    if creating and os.path.lexists(output):
        raise FileExistsError(f"Existing stage {output}. Use --verify-only or a new output.")
    src, dst = source.resolve(), output.resolve()
    if src == dst or src in dst.parents or dst in src.parents:
        raise ValueError("Source and output must be disjoint stage directories")
    check(source, TREK16 if bank else TREK15 if wedge else TREK13)
    if not creating:
        check(output, TREK17 if bank else TREK16 if wedge else TREK15)
    return source, output


def _report(source, stage, creating, bank=False):
    if bank:
        import bank_collision as ground
        import bank_scenery as art
        before, after, shape = TREK16, TREK17, BANK_GEOMETRY
    else:
        import rim_collision as ground
        import rim_scenery as art
        before, after, shape = TREK13, TREK15, GEOMETRY
    floor = ground.build if creating else ground.verify
    scene = art.build if creating else art.verify
    # Scenery derives the same geometry from the untouched input collision.
    # Never feed the already converted floor back into either producer.
    collision = floor(source / FLOOR, stage / FLOOR)
    scenery = scene(source / SCENE, source / FLOOR, stage / SCENE)
    for name, record in ((FLOOR, collision), (SCENE, scenery)):
        if record.get("source") != before[name] or record.get("archive") != after[name]:
            raise ValueError(f"Producer identity mismatch for {name}")
        if record.get("geometry") != shape:
            raise ValueError(f"Unexpected shared geometry for {name}")
    report = dict(source=check(source, before), stage=check(stage, after),
                  changed=[FLOOR, SCENE], preserved=sorted(QUESTS),
                  collision=collision, scenery=scenery)
    # A malformed producer report must not cause a published build followed
    # by a CLI failure while serializing its verification result.
    json.dumps(report, allow_nan=False)
    return report


def _wedge_report(source, stage, creating):
    import wedge_scenery
    produce = wedge_scenery.build if creating else wedge_scenery.verify
    result = produce(source / SCENE, source / FLOOR, stage / SCENE)
    if (result.get("source"), result.get("collision"), result.get("archive")) != (
            TREK15[SCENE], TREK15[FLOOR], TREK16[SCENE]):
        raise ValueError("Unexpected input, collision or output in scenery proof")
    report = dict(source=check(source, TREK15), stage=check(stage, TREK16),
                  changed=[SCENE], preserved=sorted([FLOOR, *QUESTS]), scenery=result)
    json.dumps(report, allow_nan=False)
    return report


def build(source, output, *, wedge=False, bank=False):
    """Publish all five files together after rereading the staged tree."""
    source, output = _paths(source, output, True, wedge, bank)
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".trek15-", dir=output.parent) as scratch:
        stage = Path(scratch) / "stage"
        for name in ([FLOOR, *QUESTS] if wedge else QUESTS):
            dest = stage / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source / name, dest)
        report = _wedge_report(source, stage, True) if wedge else _report(source, stage, True, bank)
        if os.path.lexists(output):
            raise FileExistsError(output)
        stage.rename(output)
    return report


def verify(source, output, *, wedge=False, bank=False):
    """Verify both complete manifests, rerun geometry checks and reread both."""
    source, output = _paths(source, output, False, wedge, bank)
    return _wedge_report(source, output, False) if wedge else _report(source, output, False, bank)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--tools", type=Path, required=True)
    parser.add_argument("--verify-only", action="store_true")
    steps = parser.add_mutually_exclusive_group()
    steps.add_argument("--bank", action="store_true", help="Trek 16 to 17 bank and scenery")
    steps.add_argument("--wedge", action="store_true", help="Trek 15 to 16 scenery only")
    args = parser.parse_args(argv)
    tools = args.tools.resolve()
    for name in ("arcpack.py", "mod.py", "sbc.py"):
        if not (tools / name).is_file():
            parser.error(f"Missing converter {tools / name}")
    sys.path.insert(1, str(tools))
    try:
        report = (verify if args.verify_only else build)(args.source, args.output, wedge=args.wedge, bank=args.bank)
    finally:
        sys.path.remove(str(tools))
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
