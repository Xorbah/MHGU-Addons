"""Read-only check of guest synchronization commits against native drawn XYZ.

Run with the guest log only. This corroborates specific corrections. Use
audit.py and verify_critical.py for whole runs, including untouched steps.
"""
import argparse
import json
from math import dist, isfinite
from pathlib import Path
from audit import readlines, draws


def measure(path):
    poses, duplicates = {}, set()
    for frame, epoch, tick, pos in draws(path):
        if frame in poses:
            duplicates.add(frame)
        poses[frame] = epoch, tick, pos
    results, sweeps, rises = [], [], []
    covered = set()
    seen = set()
    for line in readlines(path):
        if "[trek-rise] " in line:
            fields = line.split("[trek-rise] ", 1)[1].split()
            if (len(fields) != 16 or fields[:12:2] != ["f", "tick", "serial", "under", "native", "previous"]
                    or fields[12] != "at"):
                raise ValueError("Incomplete bank correction")
            frame, tick, serial = map(int, fields[1:6:2])
            lift, native, previous = map(float, fields[7:12:2])
            xyz = list(map(float, fields[13:]))
            if (frame <= 0 or tick <= 0 or not 0 <= serial <= 65535 or frame in covered or
                    not all(isfinite(x) for x in (lift, native, previous, *xyz)) or
                    not (0 < lift <= 28 and 0 < native <= 160 and 0 < previous <= 160)):
                raise ValueError("Invalid or duplicate bank correction")
            covered.add(frame)
            a, b = poses.get(frame-1), poses.get(frame)
            step = None
            # During a bridge, the last consumed tick can stay frozen. Use
            # consecutive actor draws and the final position, never the marker.
            if (a and b and not duplicates.intersection((frame-1, frame)) and a[0] == b[0] > 0
                    and all(isfinite(x) for x in (*a[2], *b[2])) and dist(b[2], xyz) <= .025):
                step = round(dist(a[2], b[2]), 4)
            rises.append(dict(frame=frame, tick=tick, local_serial=serial, lift=lift, native=native,
                              previous=previous, drawn_step=step, matched=step is not None and
                              abs(step-previous) <= .025 and step <= 160))
        if "[trek-sweep] " in line:
            fields = line.split("[trek-sweep] ", 1)[1].split()
            if len(fields) != 10 or fields[::2] != ["f", "tick", "serial", "native", "prefix"]:
                raise ValueError("Incomplete guest sweep")
            frame, tick, serial = map(int, fields[1:6:2])
            native, prefix = map(float, fields[7:10:2])
            if (frame in covered or frame <= 0 or tick <= 0 or not 0 <= serial <= 65535
                    or not isfinite(native) or not isfinite(prefix) or not 0 < prefix < native):
                raise ValueError("Invalid or duplicate guest sweep")
            covered.add(frame)
            a, b = poses.get(frame-1), poses.get(frame)
            length = None
            if (a and b and not duplicates.intersection((frame-1, frame)) and a[0] == b[0] > 0
                    and 0 < a[1] <= tick <= b[1] and b[1]-tick <= 6
                    and all(isfinite(v) for v in (*a[2], *b[2]))):
                length = round(dist(a[2], b[2]), 4)
            # The prefix precedes any ordinary blend. Verify the actual
            # final step independently, even if a second event is present.
            sweeps.append(dict(frame=frame, tick=tick, owner_serial=serial, native=native,
                               prefix=prefix, drawn_step=length,
                               within_limit=length is not None and length <= 160))
        for name, mode, middle, value in (
            ("trek-limit", "game", "proposed", "committed"),
            ("trek-first", "game", "proposed", "committed"),
            ("trek-start", "reset", "proposed", "accepted"),
            ("trek-lag", "rollback", "advanced", "residual"),
        ):
            marker = "[" + name + "] "
            if marker not in line:
                continue
            words = line.split(marker, 1)[1].split()
            if len(words) != 12 or words[::2] != ["f","tick","serial",mode,middle,value]:
                raise ValueError("Incomplete guest correction")
            frame, tick, serial = map(int, words[1:6:2])
            amount, proposed, committed = map(float, words[7:12:2])
            if (frame <= 0 or tick <= 0 or not 0 <= serial <= 65535 or frame in seen or
                    not all(isfinite(t) and t >= 0 for t in (amount, proposed, committed))):
                raise ValueError("Invalid or duplicate guest correction")
            if name == "trek-lag":
                if not 320 <= amount <= 1500 or not 0 < proposed <= 156.01 or committed > 100.01:
                    raise ValueError("Late reset exceeds movement bounds")
                extra = dict(rollback=amount, residual=committed)
                committed = proposed
            else:
                extra = {mode: amount, "proposed": proposed}
            seen.add(frame)
            before, after = poses.get(frame-1), poses.get(frame)
            stride = None
            if (before and after and not duplicates.intersection((frame-1, frame))
                    and after[0] == before[0] and after[0] > 0
                    and 0 < before[1] <= tick and after[1]-tick in (0, 1)
                    and all(isfinite(x) for x in (*before[2], *after[2]))):
                stride = round(dist(before[2], after[2]), 4)
            # Coordinates and lengths are logged to hundredths of a unit.
            results.append(dict(kind=name, frame=frame, tick=tick, owner_serial=serial,
                                **extra, committed=committed,
                                drawn_step=stride, matched=stride is not None and abs(stride-committed) <= .025,
                                over_160=stride > 160 if stride is not None else None))
    return dict(events=len(results), steps=results, native_sweeps=sweeps, bank_corrections=rises,
                confirmed=sum(r["matched"] for r in results),
                missing=sum(r["drawn_step"] is None for r in results),
                over_160=sum(r["over_160"] is True for r in results))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("guest", type=Path)
    print(json.dumps(measure(cli.parse_args().guest), indent=2, allow_nan=False))
