"""Closed-log fixtures for the Birch companion. No installation or files required."""
from hashlib import sha256
import json
import unittest

import alder_damage
from alder_damage import Incomplete
from birch_queue import analyze


class Blob:
    def __init__(self, data):
        self.data = data

    def read_bytes(self):
        return self.data

    def read_text(self, encoding):
        return self.data.decode(encoding)


def ground(stamp, serial, publication):
    return (f"[00:00:00.{stamp}] [larch-ground] sample {serial} epoch 7 actor 42 info 66 id 0 "
            f"action 15618 time {publication} age 0.001 marker 0.05 receipt 0.05 party 1 status 1 "
            "history 0 confirmed 0 near 0 bridge 0 replay 0 old 100 50 150 hp 2 current 100 50 150 owner 2")


def pair(prefix=True, delayed=False):
    role = "[00:00:00.000] [replica] {} ready"
    enabled = "[00:00:00.001] [birch] paired damage settlement active"
    quest = "[00:00:00.002] [hpscale] quest 10106, 2 hunter(s): monster 0, HP x0.61"
    active = "[00:00:01.000] [glide] 100 11.000000 7 12 10.990000 2 5 1 100 50 150 0 0 0 100 50 150"
    close = "[00:00:10.401] [exit] code 0 (closed normally)"
    extra = [
        ground("950", 9, "10.940000"),
        "[00:00:00.965] [glide] 98 10.965000 0 0 0.000000 2 4 0 100 50 150 0 0 0 0 0 0",
        "[00:00:00.977] [field-track] used 5 hp 2 pos 100 50 150 native 2 100 50 150",
        "[00:00:00.982] [glide] 99 10.982000 0 0 0.000000 2 5 0 100 50 150 0 0 0 0 0 0",
        ground("993", 12, "10.990000"),
    ] if prefix else []
    clock = "02.345" if delayed else "01.022"
    return [
        [role.format("publisher"), enabled, quest, active,
         "[00:00:01.022] [field-hit] sent 1 amount 2",
         f"[00:00:{clock}] [damage] melee 2 target 0c178100 world 103 56 148 screen .5 .6 camera 0c100060 tone 0",
         "[00:00:02.352] [glide] 101 12.352000 7 13 12.340000 2 0 0 100 50 150 0 0 0 100 50 150", close],
        [role.format("follower"), enabled, quest, *extra, active,
         "[00:00:01.041] [field-anchor] 1 center 200.0 60.0 160.0 offset 3.0 6.0 -2.0",
         "[00:00:01.041] [damage] confirmed 2 target 0c2400b0 world 203 66 158 screen .5 .2 camera 0c100060 tone 1",
         "[00:00:01.041] [field-hit] received 1 amount 2", close]]


def archived(rows, delayed=False):
    # A BOM and CRLF distinguish the actual digests from decoded and rejoined text.
    blobs = [Blob(("\r\n".join(log) + "\r\n").encode("utf-8-sig")) for log in rows]
    snapshots = {seat: dict(sha256=sha256(blob.data).hexdigest(), bytes_read=len(blob.data),
                            partial_final_line=False)
                 for seat, blob in zip(("Gunnar.txt", "Lyra.txt"), blobs)}
    ref = dict(snapshots=snapshots, identity=dict(matches=True),
               damage=dict(verified_by_kind={} if delayed else {"melee": dict(events=1, amount=2)},
                           unverified_display_ids=[1] if delayed else []),
               receipts=dict(owner_sequence_complete=True, missing=[], wrong=[], recaps=[],
                             owner_events=1, received=1, damage=2, start=2, guest_total=2, end=0))
    return *blobs, Blob(json.dumps(ref).encode("utf-8-sig"))


class ClosedQueue(unittest.TestCase):
    def reject(self, logs):
        # Re-pin edited fixtures. Negative tests reach the evidence gates.
        with self.assertRaises(Incomplete):
            analyze(*archived(logs))

    def test_prefix_original_lines_and_hashes(self):
        rows = pair(delayed=True)
        files = archived(rows, delayed=True)
        previous = [b.data for b in files]
        with self.assertRaisesRegex(Incomplete, "missing events or mixed epochs"):
            alder_damage.analyze(*files)
        result = analyze(*files)
        self.assertEqual([b.data for b in files], previous)
        self.assertEqual(result["log_sha256"], dict(zip(("Gunnar.txt", "Lyra.txt"),
                                                       [sha256(b).hexdigest() for b in previous[:2]])))
        self.assertEqual(result["clear_sha256"], sha256(previous[2]).hexdigest())
        self.assertEqual(result["legacy"], {"status": "refused", "reason": "missing events or mixed epochs"})
        self.assertEqual(result["guest_prefix"]["frames"], [98, 99])
        self.assertEqual(result["guest_prefix"]["lines"], [5, 7])
        self.assertEqual(result["first_active"]["guest"]["line"], 9)
        self.assertEqual(result["exceptions"][0]["guest_lines"], [10, 11, 12])
        self.assertEqual(result["exceptions"][0]["owner_lines"], [5, 6])
        self.assertEqual(result["total"], 2)

    def test_legacy_accepted_without_prefix(self):
        files = archived(pair(prefix=False))
        original, companion = alder_damage.analyze(*files), analyze(*files)
        self.assertEqual(companion["legacy"], {"status": "accepted"})
        self.assertEqual(companion["guest_prefix"]["count"], 0)
        for k, original_value in original.items():
            self.assertEqual(companion[k], original_value)

    def test_unbound_after_binding_or_wrong_role(self):
        for seat, idx in ((0, 3), (0, 6), (1, 8), (1, 12)):
            with self.subTest(seat=seat, idx=idx):
                logs = pair()
                logs[seat].insert(idx, logs[1][4].replace("98 10.965000", "102 12.720000")
                                  .replace("00.965", "02.720") if idx > 3 else logs[1][4])
                self.reject(logs)

    def test_disputed_startup(self):
        for seat, idx, old, new in [
            (1, 4, "98 10.", "97 10."), (1, 6, "99 10.", "98 10."),
            (1, 8, "100 11.", "101 11."), (1, 4, "10.965", "10.995"),
            (1, 4, "0 0 0.000000", "7 0 0.000000"), (1, 4, "0 0 0.000000", "0 8 0.000000"),
            (1, 4, "0.000000", "0.000001"), (1, 4, "0.000000", "0.0"),
            (1, 6, "2 5 0", "2 5 1"), (1, 6, "2 5 0", "1 5 0"), (1, 4, "100 50", "nan 50"),
            (1, 5, "native 2", "native 1"), (1, 5, "hp 2", "hp 1"),
            (1, 3, "epoch 7", "epoch 8"), (1, 7, "epoch 7", "epoch 0"),
            (1, 7, "owner 2", "owner 1"), (1, 7, "hp 2", "hp 1"),
            (1, 7, "sample 12", "sample 11"), (1, 7, "10.990000", "10.980000"),
            (1, 7, "current 100", "current 103"), (1, 8, "7 12", "8 12"),
            (1, 8, "7 12", "7 0"), (1, 8, "10.990000 2", "10.990000 1"),
            (1, 8, "01.000", "01.030"), (0, 3, "01.000", "01.060"),
            (0, 3, "7 12", "0 0"), (0, 6, "7 13", "8 13"),
            (0, 1, "birch", "other"), (1, 2, "10106", "10107")]:
            with self.subTest(seat=seat, index=idx, old=old, new=new):
                rows = pair()
                self.assertIn(old, rows[seat][idx])
                rows[seat][idx] = rows[seat][idx].replace(old, new)
                self.reject(rows)

    def test_missing_context_late_epoch_or_early_contact(self):
        for idx in (3, 7, 8):
            rows = pair()
            del rows[1][idx]
            self.reject(rows)
        for tag in ("field-hit", "field-loss", "field-anchor", "damage", "alder-label", "birch-floor"):
            rows = pair()
            rows[1].insert(6, f"[00:00:00.979] [{tag}] unexpected")
            self.reject(rows)
        for extra in (ground("995", 20, "10.990000").replace("epoch 7", "epoch 8"),
                      "[00:00:01.118] [larch-ground] pause 53 epoch 8 last 52",
                      "[00:00:01.118] [glide] 105 11.118000 8 15 11.100000 2 5 1 100 50 150 0 0 0 100 50 150"):
            rows = pair()
            rows[1].insert(-1, extra)
            self.reject(rows)

    def test_original_packet_anchor_timing_and_evidence_gates(self):
        for seat, idx, old, new in [
            (0, 4, "sent 1", "sent 2"), (0, 5, "tone 0", "tone 2"),
            (1, 9, "anchor] 1", "anchor] 2"), (1, 9, "offset 3", "offset 4"),
            (1, 10, "203 66", "202 66"), (1, 10, "confirmed 2", "confirmed 3"),
            (1, 11, "received 1", "received 2"), (1, 11, "01.041", "01.080"),
            (1, 12, "code 0", "code 1"), (0, 0, "publisher", "follower")]:
            with self.subTest(seat=seat, idx=idx, new=new):
                rows = pair()
                self.assertIn(old, rows[seat][idx])
                rows[seat][idx] = rows[seat][idx].replace(old, new)
                self.reject(rows)
        for field, key, value in [
            ("receipts", "received", 0), ("receipts", "end", 1), ("receipts", "wrong", [1]),
            ("receipts", "recaps", [1]), ("identity", "matches", False),
            ("damage", "verified_by_kind", {}), ("damage", "unverified_display_ids", [1])]:
            a, b, c = archived(pair())
            ref = json.loads(c.data)
            ref[field][key] = value
            with self.subTest(field=field, key=key), self.assertRaises(Incomplete):
                analyze(a, b, Blob(json.dumps(ref).encode()))

    def test_full_sources_including_ignored_diagnostic_bytes_must_match(self):
        for i in (0, 1):
            files = archived(pair())
            files[i].data = files[i].data.replace(b"closed normally", b"closed slightly")
            with self.assertRaises(Incomplete):
                analyze(*files)
        for key, value in (("partial_final_line", True), ("bytes_read", 0), ("sha256", "0" * 64)):
            a, b, c = archived(pair())
            ref = json.loads(c.data)
            ref["snapshots"]["Lyra.txt"][key] = value
            with self.assertRaises(Incomplete):
                analyze(a, b, Blob(json.dumps(ref).encode()))


if __name__ == "__main__":
    unittest.main()
