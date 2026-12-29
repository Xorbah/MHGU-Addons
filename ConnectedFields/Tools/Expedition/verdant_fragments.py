"""Local SevenLip, SevenBank and FiveBank scenery corrections.

Run on A01 after the generated detail passes and on Canopy A07. All A01
indices are preserved, including the full walkable deck and native prefix.
"""
from hashlib import sha256
import struct

import numpy as np

from canopy_pass import _check, _read, _triangle_signatures, _unit


# Three adjacent shoulder posts seen edge-on from FiveBank. The nearest
# surveyed deck is below -2800 here, so the lowered rim still covers it.
_SHOULDER = (
    (46126.566, -674.783, -10080.115, -2450., 3),
    (46249.891, -687.411, -10053.125, -2390., 3),
    (46402.957, -814.016, -10055.264, -2480., 4),
)

# A07. The large lower flap is attached only at the upper edge between
# (52730,2309,1810) and (53712,3261,953). The small adjacent lip contains
# three more free tips. Include every matching alpha pass of the flap.
_WING = (
    (8,12,(0,1,2,3,9,10,11,12,16,17,18,19,20),
     "8a4958eb7fc64cce42db3f27d7b3c047b3d29e4f4dc9609633e3b221179a054c"),
    (19,22,(0,1,2,3,4,5,6),
     "db866658342594a82e9f9fba98c139c735f60099061567700a6cc67211fc915b"),
    (20,23,(13,19,20,21,22,42,43,44,58,59,60),
     "16d6bbd15de2e4bf23fa45a62ffdc1da2bb50ce4523e246056f59db2e2e9630c"),
)


def _wing(blob, m, day):
    from canopy_sightlines import strip_faces
    from field import origins, mod
    out = bytearray(blob)
    selected = {}
    offsets = set()
    panels = []
    for d,n,ids,digest in _WING:
        slot = d if day else n
        q = m["mesh_list"][slot]
        tri = strip_faces(m,q) + origins[7]
        _check(sha256(tri.astype("<f8").tobytes()).hexdigest()==digest,
               f"Unexpected Area 7 wing layout at slot {slot}")
        chosen = tri[list(ids)]
        _check(chosen[:,:,1].min()>1450., "Expected only the high overhang")
        panels.append(chosen)
        start = m["offsets"]["ib"]+2*q["indexStart"]
        idx = np.frombuffer(blob,"<u2",q["numIndices"],start)
        _check(len(idx)==4*len(tri)-1 and np.all(idx[3::4]==65535),
               "Expected independent A07 strips")
        for j in ids:
            off = start+8*j+2
            struct.pack_into("<H",out,off,int(idx[4*j]))
            offsets.update((off,off+1))
        selected[slot] = list(ids)
    def triangles(t):
        return {tuple(sorted(map(tuple,row))) for row in t}
    _check(triangles(panels[0]) == triangles(np.concatenate((panels[1],panels[2][5:]))),
           "Missing companion wing layer")
    diff = np.flatnonzero(np.frombuffer(blob,"u1")!=np.frombuffer(out,"u1"))
    _check(set(diff.tolist())<=offsets,"Unexpected A07 edit")
    result = bytes(out)
    fixed = mod.parse(result)
    for i,q in enumerate(m["mesh_list"]):
        expect = np.delete(strip_faces(m,q),selected.get(i,[]),axis=0)
        _check(np.array_equal(expect,strip_faces(fixed,fixed["mesh_list"][i])),
               f"Area 7 surviving geometry changed at slot {i}")
    return result,dict(removed={str(k):v for k,v in selected.items()},
                       opaque_faces=18,alpha_faces=13,changed_bytes=len(diff))


def _bank(v,n,ids):
    target = v[:,1].copy()
    for x,y,z,height,count in _SHOULDER:
        match = (abs(v[:,0]-x)<.01)&(abs(v[:,1]-y)<.01)&(abs(v[:,2]-z)<.01)
        _check(int(match.sum())==count and len(np.unique(v[match],axis=0))==1,
               f"Unexpected bank weld at {x}, {z}")
        target[match] = height
    moved = target!=v[:,1]
    faces = ids[moved[ids].any(1)]
    _check(len(faces)==8 and len(np.unique(ids))==ids.size and
           np.isin(np.flatnonzero(moved),faces).all(),"Unexpected bank topology")
    old = v[faces]
    new = old.copy()
    new[:,:,1] = target[faces]
    a,b = _unit(old),_unit(new)
    alignment = (a*b).sum(1)
    _check(np.all(n[faces]==np.rint(a*127)[:,None,:]) and np.all(alignment>.6)
           and np.array_equal(np.sign(a[:,1]),np.sign(b[:,1])),
           "Unexpected bank normals or orientation")
    v[moved,1] = target[moved]
    n[faces] = np.rint(b*127).astype("i1")[:,None,:]
    return np.flatnonzero(moved),faces,old,new,round(float(alignment.min()),6)


def _fold(v,ids,overlay):
    # This lining has no travel surface above it. Its remote apex is used
    # by two detached triangles and a single Fern overlay (different ordinal
    # on Sync). Fold each private apex onto the shared seam vertex. Do not
    # touch the remaining vertices, which are shared in the overlay.
    lift = 1.6 if overlay else 0.
    tip = np.array((52873.793,1560.935+lift,1701.866))
    seam = np.array((49377.738,1648.311+lift,848.512))
    affected = np.flatnonzero((abs(v-tip)<.01).all(1))
    rows = np.flatnonzero(np.isin(ids,affected).any(1))
    _check(len(affected)==len(rows)==(1 if overlay else 2) and
           all(np.count_nonzero(ids==i)==1 for i in affected),"Unexpected shared wing apex")
    anchors = [(49057.098,1208.536+lift,1959.032)]
    if not overlay:
        anchors.append((49721.703,2618.4,-421.378))
    ends = []
    for j in rows:
        f = ids[j]
        matches = np.flatnonzero((abs(v[f]-seam)<.01).all(1))
        _check(len(matches)==1,"Unexpected wing seam")
        edge = f[matches[0]]
        apex, = f[np.isin(f,affected)]
        last, = f[(f!=edge)&(f!=apex)]
        ends.append(v[last])
        v[apex] = v[edge]
    _check(all(any(np.allclose(pt,a,rtol=0,atol=.01) for pt in ends) for a in anchors),
           "Unexpected wing corner")
    return affected,rows.tolist()


def _generated(blob,m,deck):
    _check(m["version"]==0xd4 and m["meshes"]>=deck+53 and
           m["mesh_list"][deck]["numVertices"]==7572, "Expected packed Frontier A01")
    out = bytearray(blob)
    allowed = np.zeros(len(blob),bool)
    before,after,report = [],[],{}
    for rel in (4,11,18,51):
        slot = deck+rel
        v,n,ids,start,stride = _read(out,m,slot)
        bounds = v.min(0),v.max(0)
        if rel in (4,11):
            moved,faces,left,right,dot = _bank(v,n,ids)
            allowed[start+stride*moved[:,None]+np.arange(4,8)] = True
            allowed[start+stride*faces[:,:,None]+np.arange(12,15)] = True
            before.append(left)
            after.append(right)
            report[str(slot)] = dict(vertices=len(moved),faces=len(faces),minimum_normal_dot=dot)
        else:
            moved,rows = _fold(v,ids,rel==51)
            allowed[start+stride*moved[:,None]+np.arange(12)] = True
            report[str(slot)] = dict(folded_apices=len(moved),triangles=rows)
        _check(np.array_equal(bounds[0],v.min(0)) and np.array_equal(bounds[1],v.max(0)),
               "Unexpected change to panel extent")
    _check(_triangle_signatures(before)==_triangle_signatures(after)==8,
           "Mismatch between bank windings")
    diff = np.frombuffer(blob,"u1")!=np.frombuffer(out,"u1")
    _check(not (diff&~allowed).any(),"Unexpected edit outside the decorative vertices")
    return bytes(out),dict(panels=report,opposite_pairs=8,changed_bytes=int(diff.sum()))


def patch(blob,key,room):
    """Return corrected MOD and audit data. No files or clients are touched."""
    _check(key in ("day","night","sync") and room in (1,7),"Unknown fragment target")
    from field import mod
    m = mod.parse(blob)
    if room == 1:
        fixed,stats = _generated(blob,m,63 if key=="day" else 72)
    else:
        fixed,stats = _wing(blob,m,key=="day")
    return fixed,dict(variant=key,room=room,**stats)
