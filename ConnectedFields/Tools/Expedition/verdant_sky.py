"""Trim the Ridge37 and Ridge78 cliff remnants in the Canopy visual models.

The numbers below are *decoded, nondegenerate* triangle ordinals in the
pinned input MODs. A03 already contains inactive strips from canopy_flags.
No repacking, vertex changes, collision edits or material changes are needed.
"""
from hashlib import sha256
import struct

import numpy as np


PINS = {
    3: {"day": "e74a8eace56b065192105b6769b7a9bfa2658a9189bee276a5f7420b8143063b",
        "night": "3c6affe027b6c7e0e63900bd6c60f7a42b25cb019cec6344b9d78d5dac468a78"},
    8: {"day": "3039d36b0bc671b3b21dd00feebc2f2dad473694344f61e45155430b7aaae676",
        "night": "ecfc64b2fde0973ca36c42c458fc53a02fe1970eb8c6c21f381bf9e2602da548"},
}
# Day slot, night/sync slot, exact material, live count, visible debris.
CUTS = {
    3: (
        # Hanging tip, lower lip of the suspended crest, isolated diagonal.
        (3, 3, "XfB_W_0__m00_15", 1718, (332, 333, 771, 1714, 1715, 1716, 1717)),
        (19, 14, "XfB_W_0__m00_14", 672, (241, 242, 243, 244, 245, 246)),
        # Entire detached foot of the diagonal, sharing its bottom edge.
        (38, 48, "XfB_W_0__m00_50", 36, (0, 1, 2, 3)),
    ),
    8: (
        # Only the two outward-facing projections. The back wall stays.
        (25, 29, "XfB_W_0__m00_16", 700, (592, 595)),
        # Narrow upright blade, then two teeth peeking out at the trail edge.
        (31, 34, "XfB_W_0__m00_4", 111, (53, 60, 90, 91, 92, 93, 94, 95, 96, 97)),
        # The corresponding alpha pass is tessellated differently.
        (3, 78, "XfBAW_29__m00_4", 69, (49, 61, 62)),
    ),
}


def _check(ok, message):
    if not ok:
        raise ValueError(message)


def patch(blob, key, room):
    """Return new MOD bytes and JSON-friendly checks. Accept only deployed Canopy."""
    _check(room in PINS and key in ("day", "night", "sync"), "Unknown sky repair target")
    digest = sha256(blob).hexdigest()
    _check(digest == PINS[room]["day" if key == "day" else "night"],
           f"Expected Canopy A{room:02} {key}, including all previous repairs")
    from field import mod
    from canopy_sightlines import strip_faces

    model = mod.parse(blob)
    out = bytearray(blob)
    stats = {}
    changed = set()
    for day, night, material, count, ids in CUTS[room]:
        slot = day if key == "day" else night
        q = model["mesh_list"][slot]
        start = model["offsets"]["ib"] + 2*q["indexStart"]
        idx = np.frombuffer(blob, "<u2", count=q["numIndices"], offset=start)
        _check(model["material_names"][q["material"]] == material and len(idx) % 4 == 3
               and (idx[3::4] == 65535).all(), f"Unexpected A{room:02} slot {slot} strips")
        a, b, c = idx[0::4], idx[1::4], idx[2::4]
        live = np.flatnonzero((a != b) & (a != c) & (b != c))
        _check(len(live) == count and len(strip_faces(model, q)) == count,
               f"Unexpected A{room:02} slot {slot} face count")
        strips = live[list(ids)].tolist()
        for j in strips:
            # Collapse one independent strip without renumbering its neighbors.
            offset = start + 8*j + 2
            struct.pack_into("<H", out, offset, int(a[j]))
            changed.update((offset, offset + 1))
        stats[str(slot)] = dict(material=material, removed=list(ids), raw_strips=strips,
                                surviving=count-len(ids))
    fixed = bytes(out)
    diff = np.flatnonzero(np.frombuffer(blob, "u1") != np.frombuffer(fixed, "u1"))
    _check(set(diff.tolist()) <= changed, "Changed a protected byte")
    after = mod.parse(fixed)
    _check(after["mesh_list"] == model["mesh_list"] and after["vb"] == model["vb"],
           "Unexpected mesh or vertex change")
    for slot, (old, new) in enumerate(zip(model["mesh_list"], after["mesh_list"], strict=True)):
        expected = strip_faces(model, old)
        if str(slot) in stats:
            expected = np.delete(expected, stats[str(slot)]["removed"], axis=0)
        _check(np.array_equal(expected, strip_faces(after, new)),
               f"Other geometry or winding changed in A{room:02} slot {slot}")
    return fixed, dict(variant=key, room=room, source=digest, result=sha256(fixed).hexdigest(),
                       removed_faces=len(changed)//2, changed_bytes=len(diff), meshes=stats,
                       checked_meshes=model["meshes"])
