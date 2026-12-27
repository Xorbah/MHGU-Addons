"""Read-only geometry audit for the packed Frontier A01 MOD, before and after art edits.

Call verify(old_mod_bytes, new_mod_bytes, night). No stage, profile or game files
are opened. A rejected invariant raises ValueError, including under python -O.
"""
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import struct

import numpy as np


# Use the same reader as field.py without importing the profile selector.
from field_paths import tool_dir
_spec = spec_from_file_location("_fern_mod", tool_dir() / "mod.py")
_mod = module_from_spec(_spec)
_spec.loader.exec_module(_mod)

# Surveyed zero-based face starts in the shared day/night walkable deck.
_ROUTES = (
    ("0-1", 0), ("1-2", 14), ("1-6", 58), ("2-3", 198), ("2-4", 318),
    ("2-6", 420), ("3-7", 500), ("4-5", 692), ("4-6", 802), ("4-7", 928),
    ("5-6", 1038), ("5-8", 1166), ("7-8", 1296), ("8-9", 1510),
    ("9-10", 1632), ("9-11", 1870), ("10-3", 2072), ("10-11", 2344),
)
_FORMATS = {24: 0x207D603B, 28: 0x49B4F02D, 32: 0x926FD032}


def _require(ok, message):
    if not ok:
        raise ValueError(message)


def _parse(blob):
    _require(len(blob) >= 132 and blob[:6] == b"MOD\0\xd4\0", "expected a GU D4 MOD")
    _require(struct.unpack_from("<H", blob, 6)[0] == 0, "unexpected bones")
    try:
        m = _mod.parse(blob)
    except (IndexError, struct.error, AssertionError) as exc:
        raise ValueError("invalid MOD tables") from exc
    o = m["offsets"]
    _require(m["groups"] == 1 and m["meshes"] == m["envCount"], "invalid mesh/envelope count")
    _require(o["meshes"] == o["materials"] + 128 * m["materials"]
             and o["vb"] == m["envelopes_off"] + 144 * m["envCount"]
             and o["ib"] == o["vb"] + m["vbSize"]
             and m["dataEnd"] == o["ib"] + 2 * m["indices"]
             and len(blob) == m["dataEnd"] + 4, "inconsistent buffer offsets or data end")
    _require(sum(q["numVertices"] for q in m["mesh_list"]) == m["vertices"],
             "vertex count disagrees with the mesh table")
    return m


def _header(blob, model):
    header = bytearray(blob[:model["offsets"]["meshes"]])
    # Only mesh, vertex, index and envelope counts, vbSize and vb/ib/end can move.
    for start, end in ((8, 10), (12, 20), (24, 28), (52, 64), (128, 132)):
        header[start:end] = bytes(end - start)
    return header


def _rows(m, q):
    return np.frombuffer(m["vb"], "u1", offset=q["streamOff"],
                         count=q["numVertices"] * q["stride"]).reshape(-1, q["stride"])


def _deck(tri):
    _require(tri.shape == (2524, 3, 3), "unexpected deck triangle count")
    quad = tri.reshape(-1, 6, 3)
    _require(np.array_equal(quad[:, [0, 1]], quad[:, [5, 4]]), "broken deck panels")
    # Each pair is (c,b,a),(d,b,c). Both rails must continue at the next pair.
    ends, starts = quad[:-1, [3, 1]], quad[1:, [0, 2]]
    gaps = np.any(ends[:, :, [0, 2]] != starts[:, :, [0, 2]], axis=(1, 2))
    boundaries = [0] + (2 * (np.flatnonzero(gaps) + 1)).tolist()
    _require(boundaries == [first for _, first in _ROUTES], "unexpected route seams")
    height = ends[:, :, 1] - starts[:, :, 1]
    steps = np.flatnonzero(~gaps & np.any(height != 0, axis=1))
    _require(steps.tolist() == [1168] and np.allclose(height[1168], 380, rtol=0, atol=.001),
             "unexpected vertical seam or altered 10 to 3 drop")
    return {route: [first, end - 1] for (route, first), end in
            zip(_ROUTES, boundaries[1:] + [len(tri)])}


def _bounds(blob, model, slot, xyz):
    env = model["envelopes_off"] + 144 * slot
    sphere, low, high = np.frombuffer(blob, "<f4", count=12, offset=env + 16).reshape(3, 4)
    lo, hi = xyz.min(0), xyz.max(0)
    # Allow single-precision rounding at the far edge of the map.
    eps = max(.001, float(np.max(np.abs(xyz))) * 3e-7)
    _require(np.isfinite(np.frombuffer(blob, "<f4", count=32, offset=env + 16)).all()
             and np.allclose(low[:3], lo, rtol=0, atol=eps)
             and np.allclose(high[:3], hi, rtol=0, atol=eps),
             f"mesh {slot}: appended envelope does not fit the vertex bounds")
    max_dist = float(np.linalg.norm(xyz.astype(float) - sphere[:3], axis=1).max())
    _require(sphere[3] >= max_dist - eps and sphere[3] >= 0,
             f"mesh {slot}: appended sphere excludes vertices")
    return [lo.tolist(), hi.tolist()]


def verify(original_blob, updated_blob, night: bool):
    """Return JSON-friendly evidence or raise ValueError on the first discrepancy."""
    old, new = _parse(original_blob), _parse(updated_blob)
    native = 72 if night else 63
    end = native + 47
    _require(old["meshes"] == end and new["meshes"] >= end, "unexpected A01 baseline or missing meshes")
    _require(_header(original_blob, old) == _header(updated_blob, new)
             and original_blob[-4:] == updated_blob[-4:], "protected header or trailer bytes changed")
    a, b = old["mesh_list"], new["mesh_list"]
    _require(a[:native] == b[:native], "native mesh records changed")
    native_bytes = a[native]["streamOff"]
    _require(old["vb"][:native_bytes] == new["vb"][:native_bytes], "native vertex buffer changed")
    _require(new["ib"].startswith(old["ib"]), "original index prefix changed")
    e0, e1 = old["envelopes_off"], new["envelopes_off"]
    original_env = original_blob[e0:old["offsets"]["vb"]]
    _require(original_env == updated_blob[e1:e1 + len(original_env)], "original envelopes changed")

    vb, ib = native_bytes, a[native]["indexStart"]
    templates = {(q["material"], q["fmt"], q["stride"]) for q in a[:native]}
    faces = vertices = 0
    added, strides, materials = [], [], []
    geometry = sha256()
    for i in range(native, new["meshes"]):
        q = b[i]
        n, s, k = q["numVertices"], q["stride"], q["numIndices"] + 1
        _require(0 < n < 65535 and k > 0 and k % 4 == 0
                 and q["vertexStart"] == q["indexValueOffset"] == q["minV"] == 0
                 and q["maxV"] == n - 1 and q["meshIndex"] == i + 1
                 and q["streamOff"] == vb and q["indexStart"] == ib
                 and vb + n * s <= new["vbSize"] and ib + k <= new["indices"],
                 f"mesh {i}: invalid vertex/index range")
        _require(q["prim"] == 4 and q["group"] == 0 and q["envelopes"] == 1
                 and q["visible"] and q["fmt"] == _FORMATS.get(s)
                 and (q["material"], q["fmt"], s) in templates,
                 f"mesh {i}: invalid native template or topology")
        rows = _rows(new, q)
        xyz = rows[:, :12].copy().view("<f4")
        indices = np.frombuffer(new["ib"], "<u2", count=k, offset=2 * ib).reshape(-1, 4)
        ix = indices[:, :3]
        _require(np.isfinite(xyz).all() and np.all(indices[:, 3] == 65535)
                 and ix.max() < n, f"mesh {i}: invalid positions, local indices or restart markers")
        if i < end:
            prior = a[i]
            _require(s in (28, 32) and all(q[key] == prior[key] for key in
                     ("numVertices", "indexStart", "numIndices", "indexValueOffset", "vertexStart",
                      "minV", "maxV", "lod", "meshIndex")), f"mesh {i}: original draw range changed")
            before = _rows(old, prior)
            _require(np.array_equal(before[:, :12], rows[:, :12]), f"mesh {i}: positions changed")
            _require(np.array_equal(before[:, 12:16], rows[:, 12:16]), f"mesh {i}: normals changed")
            _require(np.array_equal(before[:, -1], rows[:, -1]), f"mesh {i}: vertex alpha changed")
            # Compare decoded faces as well as raw buffers so a shifted draw cannot pass.
            triangles = xyz[ix]
            old_xyz = before[:, :12].copy().view("<f4")
            old_ix = np.frombuffer(old["ib"], "<u2", count=k, offset=2 * prior["indexStart"])
            _require(np.array_equal(old_xyz[old_ix.reshape(-1, 4)[:, :3]], triangles),
                     f"mesh {i}: triangle geometry changed")
            geometry.update(triangles.tobytes())
            if i == native:
                routes = _deck(triangles)
            if prior["stride"] != s:
                strides.append(i)
            if prior["material"] != q["material"]:
                materials.append(i)
            faces += len(ix)
            vertices += n
        else:
            _require(np.all(ix[:, 0] != ix[:, 1]) and np.all(ix[:, 1] != ix[:, 2])
                     and np.all(ix[:, 0] != ix[:, 2]), f"mesh {i}: repeated triangle index")
            added.append(dict(slot=i, material=q["material"], stride=s, vertices=n, faces=len(ix),
                              bounds=_bounds(updated_blob, new, i, xyz)))
        vb += n * s
        ib += k
    _require((vb, ib) == (new["vbSize"], new["indices"]), "unreferenced vertex/index tail")
    return dict(night=bool(night), native_meshes=native, native_vertex_bytes=native_bytes,
                protected_envelopes=end, protected_indices=old["indices"], generated_meshes=end - native,
                generated_vertices=vertices, generated_faces=faces, geometry_sha256=geometry.hexdigest(),
                deck_slot=native, routes=len(routes), route_face_ranges=routes, drop_10_to_3=380,
                stride_changes=strides, material_changes=materials, appended_meshes=len(added),
                appended_faces=sum(item["faces"] for item in added), details=added)
