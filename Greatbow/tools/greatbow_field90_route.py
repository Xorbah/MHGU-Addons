"""Guide isolated Glavenus runs around the camp fence via the gamepad waypoint file."""
import json
from pathlib import Path
import time


def waypoint(row):
    area, target = row[8:10]
    x, _, z = row[10][:3]
    if area == 0 and target and z > -700:
        if x < 1300:
            return "0 1870 130"
        return "0 1720 -1400"
    return "99 0 0"


def guide(folder):
    while not (folder/"stop-routing").exists():
        for p in folder.glob("*-910-1.now"):
            if p.with_suffix(".json").exists():
                continue
            try:
                row = json.loads(p.read_text())
            except (ValueError, OSError):
                continue
            path = folder/("way"+p.stem+".txt")
            target = waypoint(row)
            if not path.exists() or path.read_text() != target:
                temp = path.with_suffix(".tmp")
                temp.write_text(target)
                try:
                    temp.replace(path)
                except PermissionError:
                    continue
                print(p.stem, row[0], row[10][:3], target, flush=True)
        time.sleep(.4)


if __name__ == "__main__":
    guide(Path.cwd())
