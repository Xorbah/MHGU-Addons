"""Lower only the surveyed decorative corners under the level follow camera.

Apply to the packed Fern Area 1 model after canopy_clearance and
canopy_underlay. Run retone and transitions afterwards so the new detail
conforms to these slopes. The packed deck, the 10→3 return wall and all
native meshes are excluded. No archive, launcher or game writes.
"""
import numpy as np

from canopy_pass import _check, _read, _triangle_signatures, _unit


# XYZ in the pre-retone model and count of matching Fern overlay vertices.
# Each shoulder position appears six times per winding. The backing has
# three corners and one shared overlay vertex. Slots are relative to the deck.
_GROUPS = (
    ('10-3 bend', (2,9), 20., (
        (32546.06,-290.,23849.19,0),
    )),
    ('7-8 approach', (4,11), 22., (
        (45621.62,-2873.11,-11141.35,6),
        (45814.88,-2888.56,-11219.02,6),
        (45823.32,-2818.91,-10460.94,3),
        (45986.38,-2857.12,-10592.35,3),
        (45995.92,-2919.30,-11252.84,6),
        (46138.60,-2902.12,-10578.86,3),
        (46190.41,-2939.36,-11284.35,6),
        (46305.91,-2953.53,-10616.45,3),
        (46408.99,-2980.35,-11312.30,6),
        (46526.08,-2994.71,-10635.23,3),
        (46628.80,-3021.48,-11333.14,6),
        (46751.68,-3060.32,-10622.55,3),
        (47259.25,-3159.22,-10472.25,0),
        (47470.27,-3189.84,-10646.17,3),
        (47482.00,-3201.54,-10430.43,0),
        (47682.84,-3222.00,-10791.59,3),
    )),
    ('5-8 approach', (5,12), 55., (
        (47804.80,-2477.67,-12510.01,0),
        (47922.84,-2510.29,-12993.20,0),
        (48102.16,-2548.62,-12344.13,0),
        (48245.82,-2580.06,-12795.54,0),
        (48551.11,-2666.97,-12232.64,0),
        (48764.09,-2700.39,-12664.96,0),
        (48798.80,-2758.15,-11963.54,0),
        (48997.56,-2823.26,-11866.30,0),
        (49021.00,-2798.30,-12336.55,0),
        (49211.98,-2862.01,-12226.25,0),
    )),
    ('7-8 lining', (18,), 20., (
        (50736.60,50.29,5880.55,1),
    )),
)


def _targets(v, rel):
    """Reject missing copies, unexpected coincidences and repeat application."""
    lift = 1.6 if rel in (49,51) else 0.
    target = v[:,1].copy()
    for name,slots,drop,posts in _GROUPS:
        for x,y,z,overlays in posts:
            if rel in slots:
                count = 3 if rel==18 else 6
            elif rel==(51 if slots==(18,) else 49):
                count = overlays
            else:
                count = 0
            match = (abs(v[:,0]-x)<.011)&(abs(v[:,2]-z)<.011)&(abs(v[:,1]-(y+lift))<.011)
            _check(int(match.sum())==count,f'{name}: unexpected weld at {x}, {z} in slot +{rel}')
            if count:
                _check(len(np.unique(v[match],axis=0))==1,'Unwelded corner')
                target[match] -= drop
    return target


def _adjust(old, new, normals, ids, target, flat):
    moved = target!=old[:,1]
    _check(moved.any() and (target<=old[:,1]).all(),'Expected a downward edit')
    faces = ids[moved[ids].any(1)]
    _check(set(np.flatnonzero(moved))<=set(faces.ravel()),'Unreferenced moved corner')
    before = old[faces]
    new[moved,1] = target[moved]
    after = new[faces]
    n0,n1 = _unit(before),_unit(after)
    alignment = (n0*n1).sum(1)
    _check((alignment>.95).all(),'Unexpected slope change')
    _check(np.array_equal(np.sign(n0[:,1]),np.sign(n1[:,1])),'Changed winding')
    if flat:
        _check(len(np.unique(ids))==ids.size,'Shared slope needs smooth normals')
        _check(np.all(normals[faces]==np.rint(n0*127)[:,None,:]),'Unexpected original normal')
        normals[faces] = np.rint(n1*127).astype('i1')[:,None,:]
    else:
        _check((normals[faces]==[0,127,0]).all(),'Unexpected lining normals')
    return moved,faces,before,after,round(float(alignment.min()),6)


def _edit(blob,m,night):
    first = 72 if night else 63
    _check(m['version']==0xd4 and m['meshes']==first+53 and
           m['mesh_list'][first]['numVertices']==7572,'Expected a pre-transition Fern A01 MOD')
    out = bytearray(blob)
    allowed = np.zeros(len(blob),bool)
    panels = {}
    paired = ([],[])
    # Scan every generated slot for unexpected copies, including the deck.
    for rel in range(53):
        slot = first+rel
        q = m['mesh_list'][slot]
        v = np.ndarray((q['numVertices'],3),'<f4',buffer=blob,
                       offset=m['offsets']['vb']+q['streamOff'],strides=(q['stride'],4))
        target = _targets(v,rel)
        if np.array_equal(target,v[:,1]):
            continue
        _check(rel in (2,4,5,9,11,12,18,49,51),'Unexpected target outside the decorative mesh set')
        w,n,ids,start,stride = _read(out,m,slot)
        flat = rel not in (18,51)
        moved,faces,left,right,dot = _adjust(v,w,n,ids,target,flat)
        _check(np.array_equal(w.min(0),v.min(0)) and np.array_equal(w.max(0),v.max(0)),
               'Mesh extrema changed')
        if rel<16:
            paired[0].append(left)
            paired[1].append(right)
        allowed[start+stride*np.flatnonzero(moved)[:,None]+np.arange(4,8)] = True
        if flat:
            allowed[start+stride*faces[:,:,None]+np.arange(12,15)] = True
        panels[str(slot)] = dict(vertices=int(moved.sum()),faces=len(faces),minimum_normal_dot=dot)
    pairs = _triangle_signatures(paired[0])
    _check(_triangle_signatures(paired[1])==pairs,'Reverse winding mismatch')
    diff = np.frombuffer(blob,'u1')!=np.frombuffer(out,'u1')
    _check(not np.any(diff&~allowed),'Bytes changed outside corner heights and slope normals')
    return bytes(out),dict(panels=panels,opposite_pairs=pairs,
        moved_vertices=sum(s['vertices'] for s in panels.values()),
        affected_faces=sum(s['faces'] for s in panels.values()),changed_bytes=int(diff.sum()),
        posts=sum(len(posts) for _,_,_,posts in _GROUPS),
        lowered_by={name:drop for name,_,drop,_ in _GROUPS},
        protected='All native geometry, the complete walking deck and the vertical 10-3 step')


def patch(blob,night):
    from field import mod
    _check(isinstance(night,bool),'Pass True for night or sync and False for day')
    return _edit(blob,mod.parse(blob),night)


def verify(before,after,night):
    expected,stats = patch(before,night)
    _check(expected==after,'Unexpected byte changes in level-camera repair')
    return stats
