"""Compare actual Alder number events between two closed, single-quest traces.

A matching submit means a draw command was emitted. Timing, presentation,
visibility and actual HP loss cannot be established from a command buffer.
"""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
from alder_damage import TONE, need

EVENT = re.compile(
    r"\[alder-label\] (queued|submit|expire) role (\w+) epoch (\d+) seq (\d+) "
    r"target ([0-9a-f]{8}) kind (\w+) amount (\d+) tone (\d+) age (-?\d+\.\d+) "
    r"submitted ([01]) offscreen ([01]) projection ([01]) no_camera ([01])")
WIRE = re.compile(r"\[field-(hit|loss)\] (sent|received) (\d+) amount (\d+)")


def read(lines, role):
    wire, events, counts = {}, {}, Counter()
    who = "sent" if role == "owner" else "received"
    for line in lines:
        fields = line.split(" ", 1)
        if len(fields) != 2:
            continue
        data = fields[1]
        if data.startswith(("[field-hit] ", "[field-loss] ")):
            hit = WIRE.fullmatch(data)
            need(hit and hit[2] == who, "unexpected receipt")
            seq = int(hit[3])
            need(seq not in wire, "duplicate receipt")
            wire[seq] = (int(hit[4]), hit[1] == "loss")
        if not data.startswith("[alder-label]"):
            continue
        m = EVENT.fullmatch(data)
        need(m and m[2] == role, "unexpected label or role")
        stage, seq = m[1], int(m[4])
        epoch, actor, kind, value, tone = int(m[3]), int(m[5], 16), m[6], int(m[7]), int(m[8])
        need(epoch and actor and 0 < value <= 99999 and seq, "invalid identity")
        age, flags = float(m[9]), tuple(map(int, m.groups()[9:]))
        identity = epoch, actor, kind, value, tone
        saved, stages = events.setdefault(seq, (identity, {}))
        need(identity == saved and stage not in stages, "changed or repeated label")
        # Log writes can race the rendering thread. Use flags and identity,
        # never require the two producer threads to print in a fixed order.
        if stage == "queued":
            need(age == -1 and not any(flags), "invalid initial state")
        if stage == "submit":
            need(0 <= age <= .930001 and flags[0], "invalid submission")
        if stage == "expire":
            need(age >= .93, "early expiry")
        stages[stage] = flags
    need(wire and set(wire) == set(events) and min(wire) == 1 and max(wire) == len(wire),
         "incomplete receipt or label sequence")
    need(len({identity[:2] for identity, _ in events.values()}) == 1, "quest or monster changed")
    for seq, ((_, _, kind, value, _), stages) in events.items():
        need("queued" in stages and wire[seq] == (value, kind == "unassigned"), "unmatched queue entry")
        counts["queued"] += 1
        if "submit" in stages:
            counts["submitted"] += 1
        if "expire" in stages:
            submitted, outside, projection, camera = stages["expire"]
            need(submitted == ("submit" in stages), "inconsistent expiry")
            counts["expired"] += 1
            if not submitted:
                counts["expired_without_submission"] += 1
                for key, flag in zip(("offscreen", "projection", "no_camera"), (outside, projection, camera)):
                    counts[key] += flag
        elif "submit" not in stages:
            counts["unresolved"] += 1
    return events, dict(counts)


def compare(owner, guest):
    a, left = read(owner, "owner")
    b, right = read(guest, "guest")
    need(set(a) == set(b), "label sequences differ")
    both = 0
    for seq, ((epoch, _, kind, value, tone), stages) in a.items():
        (other, _, peer, amount, tint), remote = b[seq]
        need(epoch == other and kind in TONE and value == amount and (tone, tint) == TONE[kind]
             and peer == ("unassigned" if kind == "unassigned" else "confirmed"), "paired identity differs")
        both += "submit" in stages and "submit" in remote
    return dict(epoch=epoch, records=len(a), owner=left, guest=right, both_submitted=both,
                limit="Draw commands only. Offscreen, projection and camera flags can overlap. "
                      "No pixel visibility or HP loss is inferred.")


def analyze(owner, guest):
    raw = [p.read_bytes() for p in (owner, guest)]
    lines = [blob.decode("utf-8-sig", errors="replace").splitlines() for blob in raw]
    for log in lines:
        need(sum("[exit] code 0" in s for s in log) == 1 and
             sum("[hpscale] quest 10106, 2 hunter(s): monster 0," in s for s in log) == 1, "expected one closed hunt")
    return dict(compare(*lines), sha256=[sha256(blob).hexdigest() for blob in raw])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("owner", type=Path)
    parser.add_argument("guest", type=Path)
    args = parser.parse_args()
    print(json.dumps(analyze(args.owner, args.guest), indent=2))
