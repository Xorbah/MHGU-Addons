"""Seat generated overhangs at intersecting Jurassic Frontier trail approaches.

All IDs are zero-based. The walkable floor and native meshes stay fixed.
Call patch(blob, variant) after canopy_camera and before decorative overlays.
"""
import numpy as np


# Original XYZ rounded to 0.1 world unit and a fixed target height. Match
# all welded occurrences, including reversed strips, plus the Fern layer at +1.6.
SHOULDER=(
    # The upper 5-8 shoulder crosses the lower 7-8 entrance.
    (48704.2,-2484.5,-9880.3,-3308),
    (48731.3,-2908.7,-9821.3,-3324),
    (48972.2,-2703.7,-10234.6,-3316),
    (49113.0,-3184.4,-10420.8,-3343),
    (49147.4,-3266.9,-10287.6,-3354),
    (49019.2,-3023.1,-10144.0,-3333),
    # Upper ridge behind the 3-7 departure.
    (32458.9,98.3,21518.8,-318),
    (32656.9,732.2,21388.0,-293),
    (32573.8,76.1,21708.0,-331),
    (33048.3,1029.8,21129.5,-244),
    (32375.3,126.,21308.9,-225),
    (32574.2,742.9,21177.5,-205),
    (32984.2,1037.3,20906.7,40),
    # Off-axis shoulder contacts at 5-8, 10-3 and 8-9.
    (47440.,-2046.,-12997.7,-2372),
    (32546.1,-231.6,23849.2,-290),
    (60579.7,-6852.2,298.8,-6890),
    # Crossing behind the 9-11 entrance.
    (58960.6,-6939.9,3694.5,-7160),
    (59155.4,-7078.5,3809.4,-7180),
)
SKIRT=(
    # Outer rim of the higher 10-3 approach. Keep the inner -9 seam fixed.
    (32672.2,-227.1,21643.0,-710),
    (32796.9,-255.5,21825.7,-710),
    (32957.7,-283.9,22089.7,-760),
    (33125.2,-333.1,22389.7,-680),
)
BED=(
    # Grade lining at the bottom of 10-3.
    (29707.8,-182.3,21575.4,-447),
    (29731.4,-210.4,21385.5,-447),
    (29973.8,-185.3,21440.3,-447),
)


# Relative mesh IDs and surveyed duplicate counts in the original Fern packs.
_GROUPS = {
    4: (SHOULDER, {k:6 for k in range(6)}),
    5: (SHOULDER, {k:6 for k in (13,15,16,17)}),
    7: (SHOULDER, {k:6 for k in range(6,13)}),
    2: (SHOULDER, {14:6}),
    17: (BED, {0:6,1:3,2:2}),
    21: (SKIRT, {0:2,1:6,2:6,3:6}),
    22: (SKIRT, {0:6,1:6,2:6,3:6}),
    49: (SHOULDER, {3:3,4:3,6:3,8:3,10:3,15:6}),
    51: (BED, {0:1,1:1,2:1}),
}
for _i in (2,4,5,7):
    _GROUPS[_i+7]=_GROUPS[_i]


def _check(ok,why):
    if not ok:
        raise ValueError(why)


def _read(blob,m,slot):
    q=m['mesh_list'][slot]
    count,stride=q['numVertices'],q['stride']
    _check(q['prim']==4 and not q['vertexStart'] and not q['indexValueOffset']
           and stride in (28,32) and (q['numIndices']+1)%4==0,
           f'Unexpected layout in mesh {slot}')
    start=m['offsets']['vb']+q['streamOff']
    v=np.ndarray((count,3),'<f4',buffer=blob,offset=start,strides=(stride,4))
    n=np.ndarray((count,3),'i1',buffer=blob,offset=start+12,strides=(stride,1))
    words=np.frombuffer(m['ib'],'<u2',count=q['numIndices']+1,
                        offset=q['indexStart']*2).reshape(-1,4)
    _check(np.all(words[:,3]==65535) and words[:,:3].max()<count and np.isfinite(v).all(),
           f'Bad strip in mesh {slot}')
    return v,n,words[:,:3].astype(int),start,stride


def _unit(faces):
    a,b,c=faces.astype(float).transpose(1,0,2)
    normals=np.cross(b-a,c-a)
    length=np.linalg.norm(normals,axis=1)
    _check((length>1.e-5).all(),'Degenerate shoulder triangle')
    return normals/length[:,None]


def _selection(v,rel):
    posts,expected=_GROUPS[rel]
    offset=1.6 if rel in (49,51) else 0.
    target=v[:,1].copy()
    for i,(x,y,z,dest) in enumerate(posts):
        mask=(abs(v[:,0]-x)<.055)&(abs(v[:,2]-z)<.055)&(abs(v[:,1]-(y+offset))<.055)
        _check(int(mask.sum())==expected.get(i,0),f'Changed weld at post {i} in relative mesh {rel}')
        if i in expected:
            _check(len(np.unique(v[mask],axis=0))==1 and dest<y,'Unwelded or raised post')
            target[mask]=dest+offset
    return target


def _triangle_signatures(faces):
    # Mesh chunks can split a double-sided panel. Count across slots.
    from collections import Counter
    keys=Counter()
    for f in faces:
        for tri in f:
            key=tuple(map(tuple,tri))
            keys[key]+=1
    _check(all(keys[k[::-1]]==n for k,n in keys.items()),'Missing opposite winding')
    return sum(keys.values())//2


def patch(blob,variant):
    """Apply only surveyed off-deck height edits, then check every changed byte."""
    from field import mod
    _check(variant in ('day','night','sync'),'Expected day, night or sync')
    start=63 if variant=='day' else 72
    m=mod.parse(blob)
    _check(m['version']==0xd4 and m['meshes']==start+53 and
           m['mesh_list'][start]['numVertices']==7572,'Expected packed Fern A01')
    result=bytearray(blob)
    allowed=np.zeros(len(blob),bool)
    changes={}
    pairs=[[],[]]
    for rel in sorted(_GROUPS):
        slot=start+rel
        old,_,idx,first,stride=_read(blob,m,slot)
        v,n,_,_,_=_read(result,m,slot)
        target=_selection(old,rel)
        moved=target!=old[:,1]
        ids=idx[moved[idx].any(1)]
        v[:,1]=target
        _check(np.array_equal(old.min(0),v.min(0)) and np.array_equal(old.max(0),v.max(0)),
               f'Envelope changed in {slot}')
        before,after=old[ids],v[ids]
        a,b=_unit(before),_unit(after)
        dot=(a*b).sum(1)
        _check((dot>.30).all(),f'Excessive tilt or fold in {slot}')
        if rel<=15 or rel in (21,22):
            pairs[0].append(before)
            pairs[1].append(after)
        if rel<=15 or rel==49:
            # These are flat-shaded independent triangles, including the fern overlay.
            _check(len(np.unique(idx))==idx.size,'Shared vertices need smooth normals')
            n[ids]=np.rint(b*127).astype('i1')[:,None,:]
            allowed[first+stride*ids[:,:,None]+np.arange(12,15)]=True
        else:
            _check(np.all(n[ids]==[0,127,0]),f'Unexpected backing normal in {slot}')
        allowed[first+stride*np.flatnonzero(moved)[:,None]+np.arange(4,8)]=True
        changes[str(slot)]=dict(vertices=int(moved.sum()),faces=len(ids),
                                 min_normal_dot=round(float(dot.min()),6))
    pair_count=_triangle_signatures(pairs[0])
    _check(_triangle_signatures(pairs[1])==pair_count,'Changed reverse panel count')
    diff=np.frombuffer(result,'u1')!=np.frombuffer(blob,'u1')
    _check(not (diff&~allowed).any(),'Unexpected byte outside post heights and normals')
    return bytes(result),dict(variant=variant,panels=changes,changed_bytes=int(diff.sum()),
        changed_posts=len(SHOULDER)+len(SKIRT)+len(BED),opposite_pairs=pair_count,
        moved_vertices=sum(q['vertices'] for q in changes.values()),
        affected_faces=sum(q['faces'] for q in changes.values()),deck_changed=False,native_changed=False)


def verify(before,after,variant):
    """Reject missing or extra edits, including omitted copies in the Fern overlays."""
    expected,stats=patch(before,variant)
    _check(after==expected,'Unexpected changes in the generated pass repairs')
    return stats
