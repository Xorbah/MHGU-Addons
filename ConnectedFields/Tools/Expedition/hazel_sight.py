"""Two height-only native scenery fits on the final Thicket A04/A05 visuals.

Use patch(the_mod_bytes, key, room) on the MOD entries inside the combined
A01 stage. No archive or filesystem operations. The key selects the original
day/night material ordering. Sync and night share these two source MODs.
"""
from hashlib import sha256

import numpy as np


ROOMS = (4, 5)
_PINS = {
    4: ("a1ef7887f36fd0bda3f0c406343b4e676d0ff03711f894e24bedd3b7d8de0b95",
        "e385afd082b2ed1fb9ed53c44f7c0f679815c9245dffed23ded0d600753db8e2"),
    5: ("0aa7950ee53385bee7ce963e7ad0451fd4f1d1bee9d16026a63e04cfa85ff883",
        "b29c4861e2cb5ca4ac8aaf97bdd58bf90d51bc3c49cdc4da51fce949ed61f38d"),
}
_SLOTS = {4: (32, 42), 5: (29, 1)}
_ORIGIN = {4: (32200., 120., 1800.), 5: (33600., 730., -15000.)}
# Exact source identity is checked first. The rounded world coordinates
# identify unique referenced corners, not a region or an entire material.
_FITS = {
    # Nine exposed feet meet the existing A01 bank. Taper the return under
    # the A04 rock over two adjoining corners rather than folding one face.
    4: (((27529, 672, 2438), 450), ((27869, 713, 2444), 395),
        ((27913, 741, 2339), 374), ((27936, 753, 2291), 361),
        ((27954, 752, 2279), 357), ((27998, 762, 2245), 345),
        ((28043, 750, 2212), 288), ((28101, 714, 2174), 271),
        ((28164, 707, 2129), 253), ((28154, 716, 2075), 425),
        ((28134, 718, 1999), 570)),
    # Taper only the dangling front tab, above the surviving side strip.
    # No bark is restored into the former camera cut or the walking corridor.
    5: (((32637, 2507, -10938), 2840), ((32736, 2507, -11037), 2810)),
}


def _check(ok, why):
    if not ok:
        raise ValueError(why)


def _normals(t):
    n = np.cross(t[:, 1]-t[:, 0], t[:, 2]-t[:, 0])
    length = np.linalg.norm(n, axis=1)
    _check(np.all(length > .01), "Invalid native face")
    return n/length[:, None], length


def patch(blob, key, room):
    """Return the patched MOD and a JSON-safe change record. Fails closed."""
    _check(room in ROOMS and key in ("day", "night", "sync"), "Unknown stage")
    ix = int(key != "day")
    pin = _PINS[room][ix]
    _check(sha256(blob).hexdigest() == pin, f"Expected Thicket {key} A{room:02}")
    from field import mod
    from canopy_sightlines import strip_faces

    slot = _SLOTS[room][ix]
    origin = np.array(_ORIGIN[room])
    model = mod.parse(blob)
    q = model["mesh_list"][slot]
    before = strip_faces(model, q).astype(float)
    points = np.unique(before.reshape(-1, 3), axis=0)
    rounded = np.rint(points + origin)
    changes = {}
    for xyz, height in _FITS[room]:
        match = points[np.all(rounded == xyz, axis=1)]
        _check(len(match) == 1, f"Ambiguous rim corner {xyz}")
        changes[tuple(match[0])] = height-origin[1]
    # Check live welded corners, excluding unreferenced copies left in the
    # vertex buffer when earlier work removed faces for camera clearance.
    for i, mesh in enumerate(model["mesh_list"]):
        if i != slot:
            tri = strip_faces(model, mesh)
            if not len(tri):
                continue
            lo, hi = tri.min((0, 1)), tri.max((0, 1))
            for p in changes:
                if np.all(lo <= p) and np.all(hi >= p):
                    _check(not np.any(np.all(tri == p, axis=2)), "External live seam")
    out = bytearray(blob)
    stride = q["stride"]
    off = model["offsets"]["vb"]+q["streamOff"]+q["vertexStart"]*stride
    v = np.ndarray((q["numVertices"], 3), "<f4", buffer=out, offset=off,
                   strides=(stride, 4))
    allow = set()
    for p, height in changes.items():
        rows = np.flatnonzero(np.all(v == p, axis=1))
        _check(len(rows) > 0, "Missing packed corner")
        for i in rows:
            allow.update(range(off+int(i)*stride+4, off+int(i)*stride+8))
        v[rows, 1] = height
    result = bytes(out)
    changed = np.flatnonzero(np.frombuffer(blob, "u1") != np.frombuffer(result, "u1"))
    _check(set(changed) <= allow and len(changed) > 0, "Unexpected stream edit")
    fixed = mod.parse(result)
    _check(model["ib"] == fixed["ib"] and model["mesh_list"] == fixed["mesh_list"],
           "Mesh or topology edit")
    after = strip_faces(fixed, fixed["mesh_list"][slot]).astype(float)
    expected = before.copy()
    for p, height in changes.items():
        expected[np.all(before == p, axis=2), 1] = height
    _check(np.array_equal(after, expected), "Unrequested corner edit")
    faces = np.flatnonzero(np.any(after != before, axis=(1, 2)))
    n0, a0 = _normals(before[faces])
    n1, a1 = _normals(after[faces])
    dot = float(np.min(np.sum(n0*n1, axis=1)))
    _check(dot > .90 and np.all(a1/a0 > .10), "Folded or collapsed rim")
    return result, dict(key=key, room=room, slot=slot, corners=len(changes),
                        vertices=len(allow)//4, faces=faces.tolist(),
                        minimumDot=round(dot, 6), minimumAreaRatio=round(float(min(a1/a0)), 6),
                        bytesChanged=len(changed), source=pin, sha256=sha256(result).hexdigest())
