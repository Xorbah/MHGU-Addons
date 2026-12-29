"""Build fresh Cedar scenery copies, or verify existing ones without writing.

Keep Expedition on PYTHONPATH. No activation, launcher, DLL or save changes.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import shutil
import tempfile

from canopy_trails import BASE, file_hash
from fern_paths import archive
from sylvan_ground import MAP, require
import hazel_sight


PINS = {
    "day": "1f1f6413eaf0d453d3cc5ad6cd1c3824b76c798bc69772d2d8957f8b09057a46",
    "night": "e6b5f586e5e62a7fd27c9c58b090ccf5dc757969f266dc4379b26498a26077ad",
    "sync": "a4e115994b5a8f8ce3f6c396c536de953ad85c154814a66ca3ea594862f7fe97",
}
HAZEL = ("04d5bb6996f362f5c1c8390166eb9471a54f971e5600cbfc7222cf7345ddad2d",
         "8201663712db776887097e3fe5dd5b10ee2cbd5a39c43037a9badd27f7b52b26")


def _other_files(root, arc):
    return {p.relative_to(root).as_posix(): file_hash(p)
            for p in (root/"mods").rglob("*")
            if p.is_file() and p not in (root/arc, root/MAP)}


def _prepare(key):
    from field import ROOT, MOD, entries
    require(key in PINS, "Unknown Cedar variant")
    raw = (BASE/"Hazel/Installed.json").read_bytes()
    require(sha256(raw).hexdigest() in HAZEL, "Unexpected Hazel release")
    prior = json.loads(raw)["builds"][key]
    require(prior["variant"] == key and prior["folder"] == "thicket-field-"+key
            and prior["stage"] == PINS[key], "Unexpected Hazel build record")
    source = ROOT/prior["folder"]
    arc = archive(key)
    require(file_hash(source/arc) == PINS[key], "Unexpected source scenery")
    require(file_hash(source/MAP) == prior["ground"]["sha256"], "Unexpected source collision")
    require(len(prior["unmodified"]) == 3 and _other_files(source, arc) == prior["unmodified"],
            "Unexpected quest files")
    rows = entries(source/arc)
    require(len(rows) == prior["entries"], "Archive directory mismatch")
    result = list(rows)
    suffix = "d" if key == "day" else "n"
    sight = {}
    for room in hazel_sight.ROOMS:
        i, = [i for i, (name, kind, _) in enumerate(rows)
              if kind == MOD and name.endswith(f"m01a{room:02}"+suffix)]
        new, sight[str(room)] = hazel_sight.patch(rows[i][2], key, room)
        result[i] = (*rows[i][:2], new)
    changed = [old[0] for old, new in zip(rows, result, strict=True) if old != new]
    require(len(changed) == 2 and set(sight) == {"4", "5"}, "Unexpected scene delta")
    report = dict(prior, source=PINS[key], changed=changed, sight=sight)
    return source, arc, result, report


def build(key, folder=None, write=False):
    """Mirror thicket_trails.build. Never overwrite an existing stage."""
    from field import ROOT, entries, arcpack
    require(key in PINS, "Unknown Cedar variant")
    folder = folder or "cedar-field-"+key
    target = ROOT/folder
    require(target.resolve().parent == ROOT.resolve() and target.name == folder
            and folder.startswith("cedar-field-") and not target.is_symlink(),
            "Expected a new cedar-field-* folder immediately under ROOT")
    if write and target.exists():
        raise FileExistsError(target)
    source, arc, result, report = _prepare(key)

    def validate(path):
        require(_other_files(path, arc) == report["unmodified"], "Quest files changed")
        require(file_hash(path/MAP) == report["ground"]["sha256"], "Collision changed")
        require(entries(path/arc) == result, "Scene failed to round-trip")

    if write:
        with tempfile.TemporaryDirectory(dir=ROOT, prefix="tmp-cedar-") as tmp:
            stage = Path(tmp)/"result"
            shutil.copytree(source/"mods", stage/"mods")
            (stage/arc).write_bytes(arcpack.build(result, 1))
            validate(stage)
            if target.exists():
                raise FileExistsError(target)
            stage.rename(target)
    else:
        validate(target)
    report.update(folder=folder, stage=file_hash(target/arc))
    return report


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run the stage builder with assertions enabled")
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("variant", choices=[*PINS, "all"])
    cli.add_argument("--folder")
    cli.add_argument("--build", action="store_true")
    cli.add_argument("--reports", type=Path)
    args = cli.parse_args()
    if args.folder and args.variant == "all":
        cli.error("--folder requires a single variant")
    for k in PINS if args.variant == "all" else [args.variant]:
        info = build(k, args.folder, args.build)
        if args.reports:
            args.reports.mkdir(parents=True, exist_ok=True)
            with (args.reports/(info["folder"]+".json")).open("x") as report_file:
                json.dump(info, report_file, allow_nan=False, indent=2)
        print(k, info["folder"], info["stage"], info["changed"], flush=True)
