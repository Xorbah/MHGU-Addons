"""Cover the exposed edge of the single connected-field sky dome.

Only A00 is touched. Push down the open boundary and its coincident alpha
copies. Do not move the interior sky rings, clouds, terrain, or deck.
"""
from collections import Counter
from hashlib import sha256

import numpy as np


ROOMS = (0,)
_BASE = {"day":"4dafcc3680339cbc8d86dddaf18d8999e24a2000ddf956c4ae1fc302252473ab",
         "night":"7d092f5ac387254f874e7e4ec0ae7769b3a61767bd50a6f161dbb74804df8c9d"}
_LIMIT = -38000.


def _check(ok, message):
    if not ok:
        raise ValueError(message)


def _rim(triangles):
    """Recover the one open ring from the position-welded, opaque dome."""
    xyz,ids = np.unique(triangles.reshape(-1,3),axis=0,return_inverse=True)
    edges = Counter(tuple(sorted((a,b))) for f in ids.reshape(-1,3) for a,b in zip(f,np.roll(f,1)))
    _check(set(edges.values())=={1,2},"Unexpected sky topology")
    ring = [k for k,n in edges.items() if n==1]
    degree = Counter(i for pair in ring for i in pair)
    _check(set(degree.values())=={2},"Sky boundary is not a closed ring")
    connected = {ring[0][0]}
    for _ in range(len(ring)):
        for a,b in ring:
            if a in connected or b in connected:
                connected.update((a,b))
    _check(connected==set(degree),"Unexpected second opening in the dome")
    return xyz[sorted(degree)]


def patch(blob,key,room=0):
    """Patch a final Sylvan-stage A00 MOD. Return verified bytes and stats."""
    _check(room==0 and key in ("day","night","sync"),"Unknown sky dome")
    day = key=="day"
    pin = _BASE["day" if day else "night"]
    _check(sha256(blob).hexdigest()==pin,"Expected unmodified Sylvan A00")
    from field import mod, origins
    from canopy_sightlines import strip_faces

    model = mod.parse(blob)
    primary = 15 if day else 82
    origin = np.asarray(origins[0],float)
    old = strip_faces(model,model["mesh_list"][primary])+origin
    ring = _rim(old)
    tips = ring[ring[:,1]>_LIMIT]
    _check((len(ring),len(tips))==((29,12) if day else (27,10)),"Unexpected exposed sky boundary")
    allowed = set()
    output = bytearray(blob)
    layers = {}
    expected = {15:16} if day else {82:13,83:7,85:3}
    for slot in ([15] if day else [82,83,84,85]):
        q = model["mesh_list"][slot]
        stride = q["stride"]
        start = model["offsets"]["vb"]+q["streamOff"]+stride*q["vertexStart"]
        v = np.ndarray((q["numVertices"],3),"<f4",buffer=output,offset=start,strides=(stride,4))
        pts = v+origin
        ids = np.flatnonzero((pts[:,None,:]==tips).all(2).any(1))
        _check(len(ids)==expected.get(slot,0),"Unexpected sky layer weld count")
        if not len(ids):
            continue
        bounds = v.min(0),v.max(0)
        v[ids,1] = _LIMIT-origin[1]
        _check(np.array_equal(v.min(0),bounds[0]) and np.array_equal(v.max(0),bounds[1]),
               "Sky layer bounds changed")
        for i in ids:
            allowed.update(range(start+stride*int(i)+4,start+stride*int(i)+8))
        layers[str(slot)] = dict(vertices=len(ids))
    result = bytes(output)
    diff = np.flatnonzero(np.frombuffer(blob,"u1")!=np.frombuffer(result,"u1"))
    _check(set(diff.tolist())<=allowed,"Changed a protected sky byte")
    after = mod.parse(result)
    for i,q in enumerate(model["mesh_list"]):
        a = strip_faces(model,q)
        b = strip_faces(after,after["mesh_list"][i])
        if i not in expected:
            _check(np.array_equal(a,b),"Changed scenery outside the sky")
            continue
        original = a+origin
        target = original.copy()
        lift = (original[:,:,None,:]==tips).all(3).any(2)
        target[lift,1] = _LIMIT
        _check(np.array_equal(target,b+origin),"Unexpected corner movement")
        def normals(t):
            n = np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0])
            length = np.linalg.norm(n,axis=1)
            _check((length>1.).all(),"Degenerate sky panel")
            return n/length[:,None]
        dot = (normals(a)*normals(b)).sum(1)
        _check((dot>.28).all(),"Sky panel reversed or became too steep")
        layers[str(i)].update(faces=int(lift.any(1).sum()),minimum_normal_dot=round(float(dot.min()),6))
    new = strip_faces(after,after["mesh_list"][primary])+origin
    new_ring = _rim(new)
    _check(len(new_ring)==len(ring) and new_ring[:,1].max()<=_LIMIT,"Sky edge still exposed")
    return result,dict(variant=key,room=0,source=pin,result=sha256(result).hexdigest(),
                       changed_bytes=len(diff),unique_positions=len(tips),layers=layers,
                       old_highest_rim=float(ring[:,1].max()),new_highest_rim=float(new_ring[:,1].max()))


def coverage(source,result,key):
    """Optional offline direction audit. Use archived visual MODs only."""
    from field import mod, origins
    from canopy_sightlines import strip_faces
    from cairn_root import intersections
    primary = 15 if key=="day" else 82
    def sky(blob):
        m = mod.parse(blob)
        return strip_faces(m,m["mesh_list"][primary])+origins[0]
    old,new = map(sky,(source,result))

    def misses(t,eye,dirs):
        dep,front = intersections(t,np.broadcast_to(eye,dirs.shape),dirs,1.,800000.)
        return int((~np.any(front&np.isfinite(dep),axis=0)).sum())

    def compare(eye,dirs):
        return dict(rays=len(dirs),before=misses(old,eye,dirs),after=misses(new,eye,dirs))

    # SylvanNight 768x432, measured world eye and target, vertical FOV 50.
    views = {
        "SevenLip": ([50890.668,57.760,6157.137],[51053.512,50.573,5695.044],
                     [(236,190),(242,200),(237,181),(237,182)]),
        "UpperSix": ([19874.660,411.121,-19604.920],[19463.900,326.239,-19351.600],
                     [(450,123),(492,121),(500,118),(489,122)]),
    }
    samples = {}
    for name,(eye,goal,pts) in views.items():
        direction = np.subtract(goal,eye)
        direction /= np.linalg.norm(direction)
        right = np.cross(direction,[0,1,0])
        right /= np.linalg.norm(right)
        up = np.cross(right,direction)
        x,y = (np.asarray(pts)+.5).T
        dirs = direction+((x-384)[:,None]*right+(216-y)[:,None]*up)*np.tan(np.deg2rad(25))/216
        samples[name] = compare(eye,dirs)
    phi = np.deg2rad(np.arange(360)+.5)
    sweep = {}
    eyes = {k:v[0] for k,v in views.items()}
    eyes["low_southeast"] = [72000.,-7500.,31000.]
    for name,eye in eyes.items():
        for pitch in (-3,0,2):
            dirs = np.column_stack([np.cos(phi),np.full_like(phi,np.tan(np.deg2rad(pitch))),np.sin(phi)])
            sweep[f"{name}_{pitch}"] = compare(eye,dirs)
    _check(all(not s["after"] for s in (*samples.values(),*sweep.values())),"Uncovered sky rays")
    return dict(pixels=samples,headings=sweep)
