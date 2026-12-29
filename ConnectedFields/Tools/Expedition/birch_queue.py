"""Reconcile closed Birch queues, accounting separately for guest startup draws.

The original Alder audit is run on the full logs first. Only a proven initial
guest draw prefix can be excluded from its epoch check. No log is rewritten.
This measures matching queue records, not a quest return or pixel visibility.
"""
import argparse
from hashlib import sha256
import json
import math
from pathlib import Path

import alder_damage as alder
from alder_damage import Incomplete, need


CONTACT = {"[field-hit]", "[field-loss]", "[field-anchor]", "[damage]",
           "[field-recap]", "[alder-label]", "[birch-floor]"}
UNBOUND = ("0", "0", "0.000000")


def _scan(lines, guest, start):
    """Identify startup strictly by original line, draw order and both clocks."""
    prefix, contact, first = [], None, None
    previous = None
    for line, raw in enumerate(lines, 1):
        parts = raw.split(maxsplit=2)
        if len(parts) < 2:
            continue
        stamp, tag = parts[:2]
        if tag in CONTACT:
            alder.ms(stamp)
            need(first is not None and alder.delta(stamp, first.stamp) > 0,
                 "damage evidence before binding")
            if contact is None:
                contact = dict(line=line, time=stamp, tag=tag)
        if tag != "[glide]":
            continue
        w = tuple(raw.split())
        alder.ms(stamp)
        need(len(w) == 19 and all(math.isfinite(float(x)) for x in w[2:]) and
             all(w[k].isdecimal() for k in (2, 4, 5, 7, 8, 9)) and w[9] in ("0", "1")
             and int(w[2]) > 0 and float(w[3]) > 0 and 0 < int(w[7]) <= 99999,
             "malformed draw")
        row = alder.Row(line, stamp, tag, w)
        if previous:
            prev = previous.words
            need(int(w[2]) > int(prev[2]) and float(w[3]) > float(prev[3])
                 and alder.delta(stamp, previous.stamp) >= 0, "unordered draw")
            if first is None:
                need(int(w[2]) == int(prev[2]) + 1, "nonconsecutive guest startup")
        if first is None:
            need(int(w[7]) == start, "startup HP differs from the receipt")
        previous = row
        if w[4:7] == UNBOUND:
            need(guest and first is None and w[9] == "0", "unexpected unbound draw")
            prefix.append(row)
            continue
        need(int(w[4]) > 0 and int(w[5]) > 0 and 0 < float(w[6]) <= float(w[3]),
             "partially bound draw")
        if not first:
            first = row
        need(first.words[4] == w[4], "mixed active epochs")
    need(first and contact, "missing active draw or damage evidence")
    return first, contact, prefix


def _ground(lines, first, prefix, start):
    """Require one Larch epoch, with a sample spanning the startup on each side."""
    active = first.words
    prior, binding, count = None, None, 0
    for n, raw in enumerate(lines, 1):
        if "[larch-ground]" not in raw:
            continue
        w = raw.split()
        need(len(w) >= 6 and w[1] == "[larch-ground]" and
             w[2] in ("sample", "pause", "accepted"), "malformed ground record")
        if w[2] == "accepted":
            continue
        need(w[4] == "epoch" and w[5] == active[4], "ground epoch differs")
        if w[2] == "pause":
            continue
        need(len(w) == 48 and w[6:16:2] == ["actor", "info", "id", "action", "time"]
             and (w[36], w[40], w[42], w[46]) == ("old", "hp", "current", "owner"),
             "malformed ground sample")
        count += 1
        if n >= first.line or not prefix:
            continue
        need(int(w[41]) == int(w[47]) == start and 0 < float(w[15]) <= float(active[3])
             and alder.delta(first.stamp, w[0]) >= 0, "ground startup HP or time differs")
        if n < prefix[0].line:
            need(float(w[15]) <= float(prefix[0].words[3])
                 and alder.delta(prefix[0].stamp, w[0]) >= 0, "late ground context")
            prior = n
        if w[3] == active[5]:
            need(not binding and w[15] == active[6] and tuple(w[43:46]) == active[16:19],
                 "ground publication differs")
            binding = n
    if prefix:
        need(prior and binding and prior < prefix[0].line <= prefix[-1].line < binding < first.line,
             "missing ground context around startup")
    return dict(samples=count, epoch=int(active[4]), prior_line=prior, binding_line=binding)


def _startup(lines, initial, through, start):
    """Confirm that startup belongs to the instrumented hunt, at full HP."""
    enabled = [n for n, s in enumerate(lines, 1) if "[birch] paired damage settlement active" in s]
    hunt = [n for n, s in enumerate(lines, 1) if "[hpscale] quest 10106, 2 hunter(s): monster 0," in s]
    need(len(enabled) == len(hunt) == 1 and enabled[0] < hunt[0] < initial.line,
         "startup outside the paired Birch hunt")
    for raw in lines[hunt[0]:]:
        if "[glide]" not in raw and "[field-track]" not in raw:
            continue
        w = raw.split()
        if alder.delta(w[0], through) > 0:
            break
        if w[1] == "[glide]":
            need(int(w[7]) == start, "HP changed before both seats bound")
        else:
            need(w[4] == "hp" and int(w[5]) == start and
                 ("native" not in w or int(w[w.index("native") + 1]) == start),
                 "marker HP changed before both seats bound")


def _archive(ref, result):
    # The closed-archive gates in alder_damage.analyze, applied to the same
    # unmodified Clear bytes after the original packet/anchor proof succeeds.
    receipts = ref["receipts"]
    need(ref["identity"]["matches"] and receipts["owner_sequence_complete"] and
         not receipts["missing"] and not receipts["wrong"] and not receipts["recaps"] and
         result["events"] == receipts["owner_events"] == receipts["received"] and
         result["total"] == receipts["damage"] == receipts["start"] == receipts["guest_total"] and
         receipts["end"] == 0, "archived receipt totals or identity differ")
    extra = result["exceptions"]
    need([e["seq"] for e in extra] == ref["damage"]["unverified_display_ids"],
         "exception set differs from original audit")
    baseline = {k: dict(v) for k, v in ref["damage"]["verified_by_kind"].items()}
    for e in extra:
        row = baseline.setdefault(e["kind"], dict(events=0, amount=0))
        row["events"] += 1
        row["amount"] += e["amount"]
    need(result["paired_queue_traces"] == baseline, "category totals differ from recorded evidence")


def _describe(row):
    w = row.words
    return dict(line=row.line, time=row.stamp, frame=int(w[2]), clock=float(w[3]),
                epoch=int(w[4]), serial=int(w[5]), published=float(w[6]), hp=int(w[7]))


def analyze(owner_path, guest_path, clear_path):
    clear = clear_path.read_bytes()
    ref = json.loads(clear.decode("utf-8-sig"))
    logs, digests = [], {}
    for name, path in (("Gunnar.txt", owner_path), ("Lyra.txt", guest_path)):
        raw = path.read_bytes()
        digest = sha256(raw).hexdigest()
        sig = ref["snapshots"][name]
        need(digest == sig["sha256"] and len(raw) == sig["bytes_read"] and
             not sig["partial_final_line"] and raw.endswith(b"\n"), "different or incomplete source log")
        logs.append(raw.decode("utf-8-sig", errors="replace").splitlines())
        digests[name] = digest

    owner, guest = logs
    start = ref["receipts"]["start"]
    a, ac, _ = _scan(owner, False, start)
    b, bc, prefix = _scan(guest, True, start)
    need(a.words[4] == b.words[4], "different active epochs")
    need(all(alder.delta(c["time"], row.stamp) > 0 for c in (ac, bc) for row in (a, b)),
         "both seats must be active before first damage")
    if prefix:
        through = b.stamp if alder.delta(b.stamp, a.stamp) >= 0 else a.stamp
        _startup(owner, a, through, start)
        _startup(guest, prefix[0], through, start)
    ground = _ground(guest, b, prefix, start)
    try:
        result = alder.audit(owner, guest)
    except Incomplete as exc:
        if not prefix or str(exc) != "missing events or mixed epochs":
            raise
        legacy = dict(status="refused", reason=str(exc))
        # Every point of packet evidence follows the entire prefix. Pass the
        # original strings, never fabricated epoch values or a replacement log.
        omit = {row.line for row in prefix}
        result = alder.audit(owner, (s for i, s in enumerate(guest, 1) if i not in omit))
        for event in result["exceptions"]:
            # Guest proof chains only occur after the prefix. Their original
            # line numbers therefore all have the same positive offset.
            event["guest_lines"] = [k + len(prefix) for k in event["guest_lines"]]
    else:
        need(not prefix, "unexpected legacy acceptance of unbound draws")
        legacy = dict(status="accepted")
    _archive(ref, result)
    result.update(status="closed_archive", legacy=legacy, log_sha256=digests,
                  clear_sha256=sha256(clear).hexdigest(),
                  guest_prefix=dict(count=len(prefix), lines=[r.line for r in prefix],
                                    frames=[int(r.words[2]) for r in prefix], hp=start,
                                    ground=ground),
                  first_active=dict(owner=_describe(a), guest=_describe(b)),
                  first_evidence=dict(owner=ac, guest=bc))
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("owner", "guest", "clear"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    print(json.dumps(analyze(args.owner, args.guest, args.clear), indent=2, allow_nan=False))
