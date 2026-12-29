"""Measure guest map corrections against the raw native and displayed XYZ on the same draw."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import argparse
import json
from math import dist, isfinite
import re


def need(condition, reason):
    if not condition:
        raise ValueError(reason)


GRANT = re.compile(r"\[birch-chart\] frame (\d+) sample (\d+) packet (\d+) receipt (\d+) "
                   r"native_hp (\d+) owner_hp (\d+) old_gap (\d+\.\d+) new_gap (\d+\.\d+)")
DISPOSITION = re.compile(r"\[birch-floor\] (\S+) epoch (\d+) actor ([0-9a-f]{8}) amount (\d+) "
                         r"kind (\S+) age (-?\d+\.\d+) ambiguous ([01])")


def measure(owner, guest):
    """Input two sets of lines. Limit analysis to a single paired night hunt."""
    foot, chart, visited = [], [], set()
    draws, pubs, epochs = {}, {}, set()
    for i, lines in enumerate((owner, guest)):
        expected = ("publisher", "follower")[i]
        roles = [l.split()[2] for l in lines if re.match(r'^\[\S+\] \[replica\] \w+ ready', l)]
        need(roles == [expected], "missing or changed role")
        need(sum("[hpscale] quest 10106, 2 hunter(s): monster 0," in s for s in lines) == 1,
             "expected one paired 10106 hunt")
        for line in lines:
            stamp, _, msg = line.partition(" ")
            if msg.startswith("[glide] "):
                words = line.split()
                need(len(words) == 19, "invalid draw")
                frame, epoch, seq = int(words[2]), int(words[4]), int(words[5])
                if not epoch or not seq:
                    continue
                epochs.add(epoch)
                hp, marker, local = map(int, words[7:10])
                xyz = list(map(float, words[10:19]))
                need(all(map(isfinite, xyz)), "invalid XYZ")
                if i:
                    need(frame not in draws, "repeated guest draw")
                    draws[frame] = seq, hp, marker, local, xyz[:3], xyz[3:6], xyz[6:9]
                else:
                    pubs.setdefault(seq, set()).add((hp, tuple(xyz[:3])))
            elif msg.startswith("[birch-chart]"):
                m = GRANT.fullmatch(msg)
                need(i == 1 and m, "malformed chart grant or incorrect role")
                frame, seq, marker, receipt, raw, goal = map(int, m.groups()[:6])
                old, new = map(float, m.groups()[6:])
                need(receipt and receipt not in visited and marker and 0 < goal < raw <= 99999
                     and raw - goal <= 32, "invalid or reused chart evidence")
                visited.add(receipt)
                chart.append(dict(frame=frame, time=stamp, serial=seq, marker=marker,
                                  receipt=receipt, raw=raw, owner=goal, before=old, after=new))
            elif msg.startswith("[birch-floor]"):
                m = DISPOSITION.fullmatch(msg)
                need(i == 0 and m, "malformed floor event or incorrect role")
                foot.append(dict(time=stamp, decision=m[1], epoch=int(m[2]), actor=m[3],
                                 amount=int(m[4]), kind=m[5], age=float(m[6]), ambiguous=bool(int(m[7]))))
    need(len(epochs) == 1 and draws and pubs, "expected a single active epoch")
    for g in chart:
        need(g["frame"] in draws, "no matching guest draw")
        s, hp, marker, use, native, packet, shown = draws[g["frame"]]
        need((s, hp, marker, use) == (g["serial"], g["raw"], g["marker"], 1), "draw identity mismatch")
        # All coordinates and distances are logged to two decimal places.
        need(abs(dist(native, packet)-g["before"]) < .025 and
             abs(dist(native, shown)-g["after"]) < .025 and g["after"] <= 12 and
             g["before"]-g["after"] >= 7.99, "rendered marker does not match grant")
        g["owner_draw_exact"] = pubs.get(s) == {(g["owner"], tuple(shown))}
    for item in foot:
        need(item["epoch"] in epochs or (item["decision"] in ("unbound", "rebound") and not item["epoch"]),
             "unrelated floor event")
    return dict(epoch=next(iter(epochs)), chart_count=len(chart), owner_draw_exact=sum(
        g["owner_draw_exact"] for g in chart), chart=chart, floor=foot,
        decisions=dict(Counter(item["decision"] for item in foot)),
        limit="The displayed position is the coordinate selected for the map. "
              "This does not establish pixel visibility or a native HP change. "
              "A missing owner draw cannot corroborate the matching publication.")


def analyze(owner, guest):
    raw = [Path(path).read_bytes() for path in (owner, guest)]
    logs = [b.decode("utf-8-sig", errors="replace").splitlines() for b in raw]
    for lines in logs:
        need(sum("[exit] code 0" in s for s in lines) == 1 and
             sum("[birch] paired damage settlement active" in s for s in lines) == 1,
             "expected a closed Birch log")
    return dict(measure(*logs), sha256=[sha256(b).hexdigest() for b in raw])


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("owner", type=Path)
    cli.add_argument("guest", type=Path)
    args = cli.parse_args()
    print(json.dumps(analyze(args.owner, args.guest), indent=2, allow_nan=False))
