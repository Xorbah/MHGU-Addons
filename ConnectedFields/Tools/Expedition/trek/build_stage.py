"""Build or verify the Trek 13 synchronized Jurassic Frontier stage.

Pass the pristine Cedar sync stage root containing mods/, a separate stage
root, and the local converter tools directory. Build publishes a new directory
only after every file passes its checks. Verification performs no writes.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import sys
import tempfile

PREFIX = "mods/Connected Frontier/romfs/nativeNX/"
SCENE = PREFIX + "arc/stage/m01n/a01.arc"
FLOOR = PREFIX + "loc/arc/stage/map_com/m01.arc"
QUESTS = {
    PREFIX + "loc/arc/quest/q0000303.arc": "a4de07c311f25640f006e9110f96aaf091f4b1383744fc27c2e623a5cf74a083",
    PREFIX + "loc/arc/quest/q0000723.arc": "f4cd5e4dc1eb3db293e663a4fb243862a14360f1454ee2667cc80b8a83dbe402",
    PREFIX + "loc/arc/quest/q0010106.arc": "c6ba2fd53b9cf26b382a900b6968e0cc06173d17a5d49c7b8508e288da1e39f4",
}
CEDAR = {
    SCENE: "19f3d4bdf3062f1f7296b7dc0cdee1e0c737414be0c467488de0de916ef42931",
    FLOOR: "fd20893e618a3961876d8a1f6c4ecb7e415331ddd8088b454fa2dda1304fa6bb",
    **QUESTS,
}
TREK13 = {
    SCENE: "0a08c64f9593e98694c59f138be8dc0cfc8a5262465d081bd4ba9c5e02930611",
    FLOOR: "2a085f768bea96e6069bfacdbd8362ff9a658afd428a42792dfac56959f93aa6",
    **QUESTS,
}


def _hash(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def _mode(path):
    info = path.lstat()
    if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        raise ValueError(f"Linked stage entry {path}")
    return info.st_mode


def check(root, expected):
    """Verify the complete tree, including directory names, before using it."""
    root = Path(root)
    if not stat.S_ISDIR(_mode(root)):
        raise ValueError(f"Expected a stage directory at {root}")
    dirs = {p.as_posix() for name in expected for p in Path(name).parents if p != Path(".")}
    todo = [root]
    seen = {}
    while todo:
        for path in sorted(todo.pop().iterdir()):
            rel = path.relative_to(root).as_posix()
            mode = _mode(path)
            if stat.S_ISDIR(mode) and rel in dirs:
                todo.append(path)
            elif stat.S_ISREG(mode) and rel in expected:
                seen[rel] = _hash(path)
                if seen[rel] != expected[rel]:
                    raise ValueError(f"Unexpected SHA-256 for {rel}")
            else:
                raise ValueError(f"Unexpected stage entry {rel}")
    if seen.keys() != expected.keys():
        raise ValueError(f"Missing stage files {sorted(expected.keys() - seen.keys())}")
    return seen


def _paths(source, output, creating):
    if not __debug__:
        raise RuntimeError("Run without -O to enable all geometry checks.")
    source, output = Path(source), Path(output)
    if os.path.lexists(output) and creating:
        raise FileExistsError(f"Use a new output directory or --verify-only for {output}")
    src, dst = source.resolve(), output.resolve()
    if src == dst or src in dst.parents or dst in src.parents:
        raise ValueError("Source and output must be disjoint stage directories")
    check(source, CEDAR)
    return source, output


def _run(source, output, creating):
    import trek_collision
    import trek_scenery
    collision = trek_collision.build if creating else trek_collision.verify
    scenery = trek_scenery.build if creating else trek_scenery.verify
    ground = collision(source / FLOOR, output / FLOOR)
    # Both producers derive their common float32 geometry from the same
    # original collision. The new m01.arc must never be used as input here.
    art = scenery(source / SCENE, source / FLOOR, output / SCENE)
    if ground["archive"] != TREK13[FLOOR] or art["archive"] != TREK13[SCENE]:
        raise ValueError("Producer results differ from the tested release")
    return ground, art


def _report(source, output, creating):
    collision, scenery = _run(source, output, creating)
    return dict(source=check(source, CEDAR), stage=check(output, TREK13),
                changed=[FLOOR, SCENE], preserved=sorted(QUESTS),
                collision=collision, scenery=scenery)


def build(source, output):
    """Create a separate sync stage. An existing destination is never reused."""
    source, output = _paths(source, output, True)
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".trek13-", dir=output.parent) as tmp:
        staged = Path(tmp) / "stage"
        for rel in QUESTS:
            dest = staged / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source / rel, dest)
        report = _report(source, staged, True)
        if os.path.lexists(output):
            raise FileExistsError(output)
        staged.rename(output)
    return report


def verify(source, output):
    """Validate both file sets and rerun both producers' independent checks."""
    source, output = _paths(source, output, False)
    check(output, TREK13)
    return _report(source, output, False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--tools", type=Path, required=True)
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()
    tools = args.tools.resolve()
    for name in ("arcpack.py", "mod.py", "sbc.py"):
        if not (tools / name).is_file():
            parser.error(f"Missing converter {tools / name}")
    sys.dont_write_bytecode = True
    sys.path.insert(1, str(tools))
    report = (verify if args.verify_only else build)(args.source, args.output)
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
