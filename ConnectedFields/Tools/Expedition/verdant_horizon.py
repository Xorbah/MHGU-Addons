"""Taper the generated outer ridge behind the Area 6 clearing.

Apply to A01, on the Fern layout or after Canopy's appended detail. Only
the last three columns of the double-sided decorative wall change. The
foot, rear skirt, collision, walkable deck and native scenery stay fixed.
"""
import numpy as np

from canopy_pass import _check, _read, _triangle_signatures, _unit


# World XYZ, new height, copies per winding. The final cap drops below
# the existing nearer ridge at SpurRise, SpurLip and EastMouth.
_POSTS = (
    (21681.191, 2785.744, -24384.062, 2700., 6),
    (22050.598, 3118.962, -24892.506, 2960., 6),
    (22007.271, 1924.931, -23574.732, 1550., 6),
    (22247.762, 2914.732, -23865.436, 2180., 6),
    (22572.502, 3264.073, -24257.979, 2410., 6),
    (22554.842, 1926.004, -23077.535,  970., 5),
    (22728.926, 2916.393, -23262.916, 1270., 5),
    (23069.877, 3265.942, -23625.992, 1460., 5),
)


def _taper(v, normals, ids):
    """Preserve the topology and recompute flat normals for the entire fan."""
    target = v[:,1].copy()
    for x,y,z,dest,count in _POSTS:
        match = (abs(v[:,0]-x)<.01)&(abs(v[:,1]-y)<.01)&(abs(v[:,2]-z)<.01)
        _check(int(match.sum()) == count and len(np.unique(v[match],axis=0)) == 1,
               f"Unexpected ridge weld at {x}, {z}")
        target[match] = dest
    moved = target != v[:,1]
    faces = ids[moved[ids].any(1)]
    _check(len(faces) == 24 and len(np.unique(ids)) == ids.size and
           (target<=v[:,1]).all() and np.isin(np.flatnonzero(moved),faces).all(),
           "Unexpected ridge topology")
    before = v[faces]
    after = before.copy()
    after[:,:,1] = target[faces]
    old, new = _unit(before), _unit(after)
    alignment = (old*new).sum(1)
    _check(np.all(alignment>.59) and np.array_equal(np.sign(old[:,1]),np.sign(new[:,1])),
           "Ridge slope or orientation changed beyond the surveyed range")
    _check(np.all(normals[faces]==np.rint(old*127)[:,None,:]),"Unexpected ridge normals")
    v[moved,1] = target[moved]
    normals[faces] = np.rint(new*127).astype("i1")[:,None,:]
    return np.flatnonzero(moved), faces, before, after, round(float(alignment.min()),6)


def patch(blob, key):
    """Return patched visual MOD bytes and a JSON-friendly delta report."""
    _check(key in ("day","night","sync"),"Expected day, night or sync")
    from field import mod
    m = mod.parse(blob)
    deck = 63 if key=="day" else 72
    _check(m["version"] == 0xd4 and m["meshes"] >= deck+53 and
           m["mesh_list"][deck]["numVertices"] == 7572, "Expected packed Frontier A01")
    out = bytearray(blob)
    allowed = np.zeros(len(blob),bool)
    panels, before, after = {}, [], []
    for slot,count in ((deck+41,11700),(deck+43,11028)):
        q = m["mesh_list"][slot]
        _check(q["numVertices"]==count and q["alpha"]==0 and
               m["material_names"][q["material"]]=="XfB_N_W_0__m00_2",
               "Unexpected ridge material or panel")
        v,n,ids,start,stride = _read(out,m,slot)
        bounds = v.min(0),v.max(0)
        moved,faces,old,new,dot = _taper(v,n,ids)
        _check(np.array_equal(v.min(0),bounds[0]) and np.array_equal(v.max(0),bounds[1]),
               "Ridge mesh bounds changed")
        before.append(old)
        after.append(new)
        allowed[start+stride*moved[:,None]+np.arange(4,8)] = True
        allowed[start+stride*faces[:,:,None]+np.arange(12,15)] = True
        panels[str(slot)] = dict(vertices=len(moved),faces=len(faces),minimum_normal_dot=dot)
    _check(_triangle_signatures(before)==_triangle_signatures(after)==24,
           "Opposite ridge panel mismatch")
    diff = np.frombuffer(blob,"u1")!=np.frombuffer(out,"u1")
    _check(not (diff & ~allowed).any(),"Unexpected change outside ridge heights and normals")
    return bytes(out),dict(variant=key,panels=panels,posts=len(_POSTS),opposite_pairs=24,
                           changed_bytes=int(diff.sum()),moved_vertices=90,affected_faces=48,
                           cap_height=1460)
