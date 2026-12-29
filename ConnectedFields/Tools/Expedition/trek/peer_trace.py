"""Join real steering calls to native draws for one owner run.

Legacy traces have only the guest action serial. They still require equality
with the owner. An extended trace binds the two counters explicitly, together
with the publication epoch. Never infer an action or fill a missing frame.
"""
from collections import Counter
from math import isfinite


def parse_hint(text):
    """Read the exact old or extended trace schema. Partial extensions fail."""
    fields = text.split()
    labels = fields[::2]
    old = ['f', 'tick', 'act', 'serial', 'yaw', 'owner', 'left']
    if len(fields) % 2 or labels not in (old, old + ['owner_serial', 'epoch']):
        raise ValueError('Incomplete or ambiguous trek-peer identity')
    values = dict(zip(labels, fields[1::2]))
    f, tick, local = [int(values[k]) for k in ('f', 'tick', 'serial')]
    if not (f >= 0 and 0 < tick <= 0xffffffff and 0 <= local <= 65535
            and values['act'] == '0002' and isfinite(float(values['left']))
            and all(0 <= int(values[k]) <= 65535 for k in ('yaw', 'owner'))):
        raise ValueError('Invalid trek-peer evidence')
    if labels == old:
        return f, tick, local
    remote, epoch = int(values['owner_serial']), int(values['epoch'])
    if not (0 <= remote <= 65535 and 0 < epoch <= 0xffffffff):
        raise ValueError('Invalid trek-peer owner serial or epoch')
    return f, tick, local, remote, epoch


def join(a, b, serial, owner, guest, hints, repeated_owner=(), repeated_guest=()):
    """Return (guest frame, steering owner frame, draw owner frame, XYZ, XYZ).

    Owner and guest entries are (frame, epoch, publication, native xyz).
    Classify missing streams only within the observed publication window.
    A missing [glide] line is absent evidence, not proof of a lost render.
    """
    stamps = {}
    owner_frames, epochs, ticks = set(), set(), set()
    conflicts = Counter()
    for f, ep, tick, p in owner:
        if not a <= f <= b:
            continue
        if not ep or not tick:
            conflicts['unbound_owner'] += 1
            continue
        if f in repeated_owner or f in owner_frames or (ep, tick) in stamps:
            conflicts['duplicate_owner'] += 1
            continue
        stamps[ep, tick] = f, p
        epochs.add(ep)
        ticks.add(tick)
        owner_frames.add(f)
    if len(epochs) > 1:
        conflicts['owner_epoch_changed'] += 1

    draws = {}
    duplicates = set(repeated_guest)
    observed = set()
    for f, ep, tick, p in guest:
        if f in draws:
            duplicates.add(f)
        draws[f] = ep, tick, p
        if (ep, tick) in stamps:
            observed.add(f)

    rows = []
    evidence, outside = set(), set()
    known = set()
    locals_seen, formats = set(), set()
    missing = Counter()
    for hint in hints:
        f, tick, local = hint[:3]
        if tick not in ticks:
            if f in observed:
                outside.add(f)
            continue
        if len(hint) == 3:
            remote, ep = local, None
        elif len(hint) == 5:
            remote, ep = hint[3:]
        else:
            conflicts['partial_identity'] += 1
            continue
        # A hint is contemporary only when its publication is on this run.
        # The transport counter does not reset on a receipt epoch change.
        if f in evidence:
            conflicts['duplicate_hint'] += 1
            continue
        evidence.add(f)
        locals_seen.add(local)
        formats.add(len(hint))
        if remote != serial:
            conflicts['owner_serial_mismatch'] += 1
            continue
        if ep is not None and (ep, tick) not in stamps:
            conflicts['hint_epoch_mismatch'] += 1
            continue
        if f not in draws:
            missing['no_guest_draw'] += 1
            continue
        draw_ep, draw_tick, xyz = draws[f]
        if ep is not None and ep != draw_ep:
            conflicts['guest_epoch_mismatch'] += 1
            continue
        if (draw_ep, tick) not in stamps:
            conflicts['unbound_steering_publication'] += 1
            continue
        if (draw_ep, draw_tick) not in stamps:
            missing['draw_outside_owner_publications'] += 1
            continue
        if draw_tick - tick not in (0, 1):
            missing['draw_tick_mismatch'] += 1
            continue
        if f in duplicates:
            continue
        steering_f = stamps[draw_ep, tick][0]
        draw_f, owner_xyz = stamps[draw_ep, draw_tick]
        rows.append((f, steering_f, draw_f, xyz, owner_xyz, draw_tick - tick))
        known.add(f)
    if len(formats) > 1:
        conflicts['mixed_trace_formats'] += 1
    if len(locals_seen) > 1:
        conflicts['guest_serial_changed'] += 1
    ambiguous = duplicates & (observed | evidence)
    if ambiguous:
        conflicts['duplicate_guest_draw'] += len(ambiguous)
    # No enumeration of an untrusted frame range. Keep raw stream presence
    # separate from matched rows, including rejected joins and endpoint lag.
    observed_frames = observed | evidence
    interior = (max(observed_frames) - min(observed_frames) + 1 - len(observed_frames)
                if observed_frames else 0)
    route_draw = min((stamps[draws[f][:2]][0] for f in observed), default=None)
    diag = dict(
        format={frozenset({3}): 'legacy_equal_serial', frozenset({5}): 'explicit'}.get(
            frozenset(formats), 'mixed' if formats else 'absent'),
        epochs=sorted(epochs), owner_serial=serial, guest_serials=sorted(locals_seen),
        identity_conflicts=dict(conflicts), unmatched_hints=dict(missing),
        guest_draw_frames=len(observed), steering_frames=len(evidence),
        owner_frames_without_publication=b - a + 1 - len(owner_frames),
        draw_without_hint=len(observed - evidence - outside),
        draw_with_hint_outside_owner_publications=len(outside),
        draw_without_in_window_hint=len(observed - evidence),
        hint_without_guest_draw=len(evidence - draws.keys()),
        draw_and_hint_unmatched=len((observed & evidence) - known),
        interior_without_in_window_evidence=interior,
        first_guest_draw_delay_owner_frames=route_draw - a if route_draw is not None else None,
        first_matched_steering_delay_owner_frames=rows[0][1] - a if rows else None,
        first_matched_draw_delay_owner_frames=rows[0][2] - a if rows else None,
    )
    return rows, diag
