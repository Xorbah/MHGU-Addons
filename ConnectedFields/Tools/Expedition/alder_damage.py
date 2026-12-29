"""Independently reconcile queued number traces for one complete, same-machine 10106 pair.

Final verification requires the original Clear.json and both log digests.
--preview reads a bounded pair of snapshots and can never certify a clear.
A queue trace does not establish drawing, hitbox, ammunition type or actual pixels.
"""
import argparse
from bisect import bisect_right
from collections import Counter
from dataclasses import dataclass
import hashlib
import json
import math
from pathlib import Path
import re

DAY = 86400000
TIMESTAMP = re.compile(r"\[([01]\d|2[0-3]):([0-5]\d):([0-5]\d)\.(\d{3})\]")
TONE = {"melee": (0, 1), "projectile": (0, 1), "report": (1, 0), "peer": (1, 0),
        "blast": (2, 2), "explosion": (2, 2), "unassigned": (3, 3)}


class Incomplete(ValueError):
    pass


def need(ok, message):
    if not ok:
        raise Incomplete(message)


def ms(text):
    m = TIMESTAMP.fullmatch(text)
    need(m, "invalid clock")
    h, m, s, u = map(int, m.groups())
    return ((h*60 + m)*60 + s)*1000 + u


def delta(a, b):
    return (ms(a) - ms(b) + DAY // 2) % DAY - DAY // 2


def xyz(w):
    v = tuple(map(float, w))
    need(len(v) == 3 and all(math.isfinite(x) and abs(x) < 150000 for x in v), "bad XYZ")
    return v


def residual(center, offset, world):
    return round(max(abs(a + b - c) for a, b, c in zip(center, offset, world)), 6)


@dataclass(frozen=True)
class Row:
    line: int
    stamp: str
    tag: str
    words: tuple


def parse(lines, guest, require_closed=True):
    side = "follower" if guest else "publisher"
    packets, rows, draws, anchors, identified = [], [], [], [], set()
    roles, quests, exits = [], set(), []
    for k, raw in enumerate(lines, 1):
        if "[replica]" in raw and " ready" in raw:
            roles.append(raw.split()[2])
        if "[hpscale] quest " in raw:
            quests.add(raw.split(": monster",1)[0][15:])
        if "[exit]" in raw:
            exits.append("code 0 " in raw)
        if not any(key in raw for key in ("[field-hit]", "[field-loss]", "[damage]",
                                          "[field-anchor]", "[glide]")):
            continue
        w = raw.split()
        tag = w[1]
        ms(w[0])
        item = Row(k, w[0], tag, tuple(w))
        if tag == "[glide]":
            identified.add(int(w[4]))
            if not guest:
                draws.append(item)
            continue
        if tag == "[field-anchor]":
            need(guest and len(w) == 11 and w[3] == "center" and w[7] == "offset", "bad anchor")
            anchors.append(int(w[2]))
        elif tag == "[damage]":
            need(len(w) == 17 and w[4] == "target" and w[6] == "world" and w[10] == "screen"
                 and w[13] == "camera" and w[15] == "tone" and re.fullmatch(r"[0-9a-fA-F]{8}", w[5])
                 and int(w[5], 16) and 0 < int(w[3]) <= 99999, "bad queue trace")
        else:
            need(tag in ("[field-hit]", "[field-loss]") and len(w) == 6 and w[4] == "amount"
                 and w[2] == ("received" if guest else "sent")
                 and int(w[3]) == len(packets) + 1 and 0 < int(w[5]) <= 99999, "packet count/order")
            packets.append(len(rows))
        rows.append(item)
    need(roles == [side] and quests == {"[hpscale] quest 10106, 2 hunter(s)"} and
         (exits == [True] or (not require_closed and not exits)),
         "not one archived two-hunter quest and clean exit")
    need(packets and len(identified) == 1 and 0 not in identified, "missing events or mixed epochs")
    need(not guest or anchors == list(range(1, len(packets) + 1)), "anchor count/order")
    selected, targets, used = [], set(), set()
    for i in packets:
        need((i >= 2 if guest else i + 1 < len(rows)), "incomplete queue chain")
        packet = rows[i]
        display = rows[i-1 if guest else i+1]
        need(display.tag == "[damage]" and display.line not in used, "nonadjacent or reused label")
        need(int(display.words[3]) == int(packet.words[5]), "label amount mismatch")
        targets.add(display.words[5])
        used.add(display.line)
        anchor = rows[i-2] if guest else None
        if guest:
            need(anchor.tag == "[field-anchor]" and anchor.words[2] == packet.words[3],
                 "anchor ID or order")
        selected.append((packet, display, anchor))
    need(len(targets) == 1, "ambiguous large target")
    need(not any(row.tag == "[damage]" and row.words[5] in targets and row.line not in used
                 for row in rows), "unpaired target queue trace")
    return selected, draws, identified.pop()


def prove(a, b, draws, draw_lines):
    p, d, _ = a
    q, r, anchor = b
    seq, amount = int(p.words[3]), int(p.words[5])
    need((p.tag, p.words[3:]) == (q.tag, q.words[3:]), "packet disagreement")
    kind = d.words[2]
    loss = p.tag == "[field-loss]"
    need(kind in TONE and (kind == "unassigned") == loss and
         r.words[2] == ("unassigned" if loss else "confirmed") and
         (int(d.words[-1]), int(r.words[-1])) == TONE[kind], "invalid category or tone")
    offset = xyz(anchor.words[8:11])
    guest_error = residual(xyz(anchor.words[4:7]), offset, xyz(r.words[7:10]))
    # Center and offset have one decimal, queue XYZ was rounded to integers.
    need(guest_error <= .6001, "guest world does not match numbered anchor")
    delivery = delta(q.stamp, p.stamp)
    wait = delta(d.stamp, p.stamp)
    local_guest = delta(q.stamp, r.stamp)
    anchor_delay = delta(r.stamp, anchor.stamp)
    need(0 <= anchor_delay <= 750 and 0 <= local_guest <= 10,
         "unverified guest processing")
    if 0 <= wait <= 10 and 0 <= delivery <= 750:
        return kind, amount, None

    # Only re-examine a missing melee classification. No search back/forward
    # past an intervening line, no nearest amount matching, no inferred loss.
    need(kind == "melee" and anchor_delay <= 10 and p.line + 1 == d.line and anchor.line + 1 == r.line
         and r.line + 1 == q.line, "ambiguous exceptional chain")
    j = bisect_right(draw_lines, p.line)
    need(0 < j < len(draws), "missing draw bracket")
    left, right = draws[j-1:j+1]
    u, v = left.words, right.words
    span = (float(v[3]) - float(u[3])) * 1000
    need(int(v[2]) == int(u[2]) + 1 and int(v[5]) == int(u[5]) + 1 and u[4] == v[4]
         and left.line < p.line < d.line < right.line and float(v[6]) > float(u[6])
         and 0 < span <= 2000 and abs(delta(right.stamp, left.stamp) - span) < 3
         and 0 <= delta(p.stamp, left.stamp) <= 100 and 0 <= delta(right.stamp, d.stamp) <= 100,
         "not an isolated owner draw interval")
    owner_world = xyz(d.words[7:10])
    errors = [residual(xyz(w[10:13]), offset, owner_world) for w in (u,v)]
    # Rounded per axis to .01 for the draw, .1 for offset, 1 for queue.
    need(min(errors) <= .5551, "owner world disagrees with transmitted offset")
    if wait > 10 and 0 <= delivery <= 750:
        reason = "owner_log_delay"
    elif wait == 0 and delivery == -1 and anchor.stamp == r.stamp == q.stamp:
        # transmit precedes the host's log statement. This is a timestamp
        # inversion, never a negative network-latency measurement.
        reason = "one_ms_log_inversion"
    else:
        raise Incomplete("unsupported timing exception")
    return kind, amount, dict(seq=seq, amount=amount, kind=kind, reason=reason,
        owner_lines=[p.line,d.line], guest_lines=[anchor.line,r.line,q.line],
        owner_target=d.words[5], guest_target=r.words[5], sent=p.stamp, owner_queue_trace=d.stamp,
        guest_queue_trace=r.stamp, receipt=q.stamp, queue_log_delta_ms=wait,
        receipt_log_delta_ms=delivery, owner_frames=[int(u[2]),int(v[2])],
        owner_frame_interval_ms=round(span,3), guest_max_axis_error=guest_error,
        owner_adjacent_draw_axis_errors=errors, offset=offset,
        owner_trace_after_lifetime=wait > 930, owner_screen=d.words[11:13],
        guest_screen=r.words[11:13])


def audit(owner, guest, require_closed=True):
    host, draws, epoch = parse(owner, False, require_closed)
    other, _, other_epoch = parse(guest, True, require_closed)
    need(epoch == other_epoch and len(host) == len(other), "different epoch or event count")
    lines = [x.line for x in draws]
    counts, amounts, extra = Counter(), Counter(), []
    for p, q in zip(host, other):
        kind, amount, evidence = prove(p, q, draws, lines)
        counts[kind] += 1
        amounts[kind] += amount
        if evidence:
            extra.append(evidence)
    return dict(epoch=epoch, events=len(host), total=sum(amounts.values()),
        paired_queue_traces={k:dict(events=counts[k], amount=amounts[k]) for k in sorted(counts)},
        exceptions=extra, limit="Matching queue traces only. No pixel visibility, impact, ammunition, "
                               "latency or additional damage is inferred. Losses remain unassigned.")


def analyze(owner, guest, clear):
    ref = json.loads(clear.read_text(encoding="utf-8-sig"))
    records = []
    digests = {}
    for name, path in (("Gunnar.txt", owner), ("Lyra.txt", guest)):
        raw = path.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        sig = ref["snapshots"][name]
        need(digest == sig["sha256"] and len(raw) == sig["bytes_read"] and
             not sig["partial_final_line"] and raw.endswith(b"\n"), "different or incomplete source log")
        records.append(raw.decode("utf-8-sig", errors="replace").splitlines())
        digests[name] = digest
    result = audit(*records)
    receipts = ref["receipts"]
    need(ref["identity"]["matches"] and receipts["owner_sequence_complete"] and
         not receipts["missing"] and not receipts["wrong"] and not receipts["recaps"] and
         result["events"] == receipts["owner_events"] == receipts["received"] and
         result["total"] == receipts["damage"] == receipts["start"] == receipts["guest_total"] and
         receipts["end"] == 0, "archived receipt totals or identity differ")
    extra = result["exceptions"]
    need([e["seq"] for e in extra] == ref["damage"]["unverified_display_ids"],
         "exception set differs from original audit")
    baseline = {k:dict(v) for k,v in ref["damage"]["verified_by_kind"].items()}
    for e in extra:
        row = baseline.setdefault(e["kind"],dict(events=0,amount=0))
        row["events"] += 1
        row["amount"] += e["amount"]
    need(result["paired_queue_traces"] == baseline, "category totals differ from recorded evidence")
    result.update(status="closed_archive", log_sha256=digests,
                  clear_sha256=hashlib.sha256(clear.read_bytes()).hexdigest())
    return result


def preview(owner, guest):
    """Read fixed prefixes of both logs. Never trim interior, disputed or unmatched events."""
    sizes = [path.stat().st_size for path in (owner, guest)]
    records = []
    for path, size in zip((owner, guest), sizes):
        with path.open("rb") as f:
            buf = f.read(size)
        need(len(buf) == size, "source changed during capture")
        records.append(buf.rpartition(b"\n")[0].decode("utf-8-sig",errors="replace").splitlines())
    result = dict(status="provisional", byte_limits=sizes)
    try:
        result.update(audit(*records, require_closed=False))
    except (Incomplete, IndexError, ValueError) as exc:
        result.update(status="provisional_incomplete", reason=str(exc),
                      limit="Incomplete or disputed sample. No attribution certified. Recheck after exit.")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("owner", "guest"):
        parser.add_argument(key, type=Path)
    parser.add_argument("clear", type=Path, nargs="?")
    parser.add_argument("--preview", action="store_true")
    args = parser.parse_args()
    if args.preview == (args.clear is not None):
        parser.error("supply a Clear.json or --preview")
    result = preview(args.owner, args.guest) if args.preview else analyze(args.owner, args.guest, args.clear)
    print(json.dumps(result, indent=2, allow_nan=False))
