"""Blend the exposed cliff tips seen across the final Verdant clearing.

Input is one unmodified Verdant-stage visual MOD. Heights are local to each
map piece on disk, so the profiles run in translated world coordinates. All
welded copies use the same height, including the reversed generated sheets.
No strips, material bytes, native shading, deck or collision data are edited.
"""
from hashlib import sha256

import numpy as np

from canopy_pass import _check, _read, _triangle_signatures, _unit


ROOMS = (1, 8, 9)
_PINS = {
    1: ("26bb3eea73ab17f3afa740a1aa9849712f10fe03b60ab339dba70efa09a0f27d",
        "e3c448124dbf54d2c80e8390185ad6762fd0217cf53fe07a65bf25079cabae9c",
        "6bad3b6609d8ba316a87976f078febb8418ec8443adca466549faab4f093b6a8"),
    8: ("0a43efa35a336eacd00b042ee6ec2cdcdd57b1b7bf44d57bd782e27ff5fb9140",
        "7384eea75903eac79a3900828fc71c2567eea6e64ad51ed0361e947862567b21"),
    9: ("73eb8b1be87c4602ba1a879606ce35317d229b349d4316d6fa157b1972aae8c0",
        "23d6e81dd3fea8bc702ee580bbadc32f5c00867122b1b5604b428afdfcec7a83"),
}
# Each row is one longitudinal strip along the east wall. Preserve the return
# below the bank. The cap rolls down behind the next visible ridge.
_EAST = (
    (56779,-3200), (56920,-3040), (57120,-2630), (57406,-2110), (57726,-1650),
    (57228,-3250), (57345,-3020), (57439,-2440), (57631,-1680), (57959,-910),
    (57823,-3390), (58038,-2950), (58119,-2300), (58208,-1520), (58440,-590),
)


def _ramp(p, start, end):
    return np.clip((p-start)/(end-start), 0., 1.)


def _band(p, a, b, c, d):
    return _ramp(p,a,b)*_ramp(p,d,c)


def _height(room, xyz, ridge=False):
    """Compress only above the local sill, in the surveyed panels."""
    x,y,z = xyz.astype(float).T
    h = y.copy()
    if ridge:
        _check(room==1, "Generated cliffs belong to A01")
        for post, height in _EAST:
            h[(abs(x-post)<.51)&(y>-2200)&(z>-7000)&(z<-4200)] = height
        # WestSix, two ends at different distances. Preserve the feet and
        # low seams on both. The branches above are part of the A05 tree.
        use = (x>28500)&(x<33600)&(z<-22000)
        gain = np.interp(x,[29000,30000,31000,31800,32400,33000,33600],
                           [.48,.52,.55,.59,.68,.86,1.])
        h[use] -= np.maximum(0,y[use]-860)*(1-gain[use])
        use = (x>23600)&(x<27050)&(z>-19000)&(z<-15400)
        gain = np.interp(z,[-19050,-18000,-17500,-17000,-16500,-16000,-15500],
                           [.48,.49,.53,.68,.85,.96,1.])
        h[use] -= np.maximum(0,y[use]-1750)*(1-gain[use])*1.46
    elif room==1:
        # Only the selected outer rock and exact seam mates use this profile.
        across = .56*x+.83*(z+6500)
        gain = _band(x,-11000,-8500,850,3250)*_band(across,-5500,-2630,1550,3700)
        h -= .75*np.maximum(0,y-2190)*gain
    elif room==8:
        gain = _band(x,45400,47500,50000,52300)*_band(z,-14100,-12400,-9200,-7400)
        h -= .78*np.maximum(0,y+460)*gain
    elif room==9:
        # The spire and distant ledge are separate physical layers. Preserve
        # all of the rock between them and the ground below each layer.
        near = _band(x,57100,58100,61700,63600)*_band(z,-3700,-2700,-800,430)
        far = _band(x,63900,65700,67300,68400)*_band(z,-900,680,2330,3370)
        h -= (.78+.148*_ramp(z,-1900,-2700))*np.maximum(0,y+4030)*near
        h -= .75*np.maximum(0,y+3550)*far
        # A third, more distant tongue is just visible from Pass1EightLeft.
        # This free apex belongs to one face. Keep both attached corners.
        tip = (abs(x-70837.793)<.01)&(abs(z-4127.550)<.01)&(abs(y+884.481)<.01)
        h[tip] = -2100.
    return h


def _selected(m, room, deck, origin):
    """Register only referenced corners. Skip retired and culled geometry."""
    from canopy_sightlines import strip_faces
    # Include the blended faces crossing the rim. Moving only their shared
    # edge would fold the outer strip back against the opaque panel.
    slots = range(deck if room==1 else m["meshes"])
    points = np.unique(np.concatenate([strip_faces(m,m["mesh_list"][i]).reshape(-1,3)
                                       for i in slots]),axis=0)
    top = _height(room,points+origin)-origin[1]
    changed = abs(points[:,1]-top)>.0005
    return {tuple(p):float(h) for p,h in zip(points[changed],top[changed])}


def _inspect(old, new):
    changed = np.any(old!=new,axis=(1,2))
    if not changed.any():
        return 0,1.
    a = _unit(old[changed])
    b = _unit(new[changed])
    dot = (a*b).sum(1)
    _check(np.all(dot>.1) and np.array_equal(np.sign(a[:,1]),np.sign(b[:,1])),
           "Cliff normal reversed or slope outside the surveyed range")
    return int(changed.sum()), round(float(dot.min()),6)


def patch(blob,key,room):
    """Return the updated model and JSON-safe proof for day, night or sync."""
    _check(room in ROOMS and key in ("day","night","sync"),"Unknown Sylvan target")
    pin = _PINS[room][0 if key=="day" else 2 if key=="sync" and room==1 else 1]
    _check(sha256(blob).hexdigest()==pin, f"Expected final Verdant-stage {key} A{room:02}")
    from field import mod, origins
    from canopy_sightlines import strip_faces

    m = mod.parse(blob)
    deck = 63 if key=="day" else 72
    origin = np.asarray(origins[room],float)
    selected = _selected(m,room,deck,origin)
    output = bytearray(blob)
    allowed = np.zeros(len(blob),bool)
    original_panels, updated_panels = [], []
    panels = {}
    changed_points = set()
    for slot,q in enumerate(m["mesh_list"]):
        ridge = room==1 and slot>=deck
        if ridge and slot-deck not in (40,41,42,43):
            continue
        stride = q["stride"]
        off = m["offsets"]["vb"]+q["streamOff"]+q["vertexStart"]*stride
        v = np.ndarray((q["numVertices"],3),"<f4",buffer=output,
                       offset=off,strides=(stride,4))
        if ridge:
            target = _height(room,v,True).astype("<f4")
        else:
            target = np.array([selected.get(tuple(pt),pt[1]) for pt in v],dtype="<f4")
        moving = np.flatnonzero(target!=v[:,1])
        if not len(moving):
            continue
        _check((target<=v[:,1]).all() and np.isfinite(target).all(),"Unexpected cliff lift")
        allowed[off+stride*moving[:,None]+np.arange(4,8)] = True
        changed_points.update(map(tuple,v[moving]))
        if ridge:
            _,normals,ids,_,_ = _read(output,m,slot)
            faces = ids[np.isin(ids,moving).any(1)]
            old = v[faces]
            # The packed source rounds one WestSix normal component a unit
            # away from the value reconstructed from its float32 positions.
            _check(np.unique(ids).size==ids.size and
                   np.all(abs(normals[faces]-np.rint(_unit(old)*127)[:,None,:])<=1),
                   "Unexpected generated panel shading")
            v[moving,1] = target[moving]
            new = v[faces]
            normals[faces] = np.rint(_unit(new)*127).astype("i1")[:,None,:]
            original_panels.append(old)
            updated_panels.append(new)
            allowed[off+stride*faces[:,:,None]+np.arange(12,15)] = True
        else:
            v[moving,1] = target[moving]
        panels[slot] = dict(vertices=len(moving),generated=ridge)
    pairs = _triangle_signatures(original_panels)
    _check(_triangle_signatures(updated_panels)==pairs and bool(pairs)==(room==1),
           "Mismatched cliff windings")
    result = bytes(output)
    diff = np.frombuffer(blob,"u1")!=np.frombuffer(result,"u1")
    _check(not (diff&~allowed).any(),"Cliff patch changed another stream")
    fixed = mod.parse(result)
    _check(m["ib"]==fixed["ib"] and m["mesh_list"]==fixed["mesh_list"],
           "Unexpected index or mesh change")
    for slot,q in enumerate(m["mesh_list"]):
        before = strip_faces(m,q)
        after = strip_faces(fixed,fixed["mesh_list"][slot])
        if slot not in panels:
            _check(np.array_equal(before,after),"Unselected mesh changed")
            continue
        _check(np.array_equal(before[:,:,[0,2]],after[:,:,[0,2]]),"Horizontal shift")
        count,dot = _inspect(before,after)
        panels[slot].update(faces=count,minimum_normal_dot=dot)
    return result,dict(room=room,variant=key,source=pin,result=sha256(result).hexdigest(),
                       changed_bytes=int(diff.sum()),unique_positions=len(changed_points),
                       opposite_pairs=pairs,panels={str(i):v for i,v in panels.items()})
