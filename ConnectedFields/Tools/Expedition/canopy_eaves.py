"""Transfer the previously reviewed Eaves and Arbor landing to the Fern day and night stages.

Apply patch(original_A01, key) before canopy_camera, then canopy_pass.
Apply patch_area5(original_A05, key) separately, before dressing the landing.
Sync already contains these repairs. No stage files are written.
"""
from hashlib import sha256
from functools import lru_cache
import struct

import numpy as np


# Input hashes cover complete, unedited Fern models, including the existing
# color and alpha choices that differ between times of day.
A01 = dict(day='dc70885537e62f8cd4fccab6deb1e5527d732b2ac4eb37d82939da0888a5e122',
           night='d0691a83db48b22d202906c21697ff8fc613c44b3d9f2bdb9e991143416d4c34',
           sync='c73576da0a51a6db43bb8cc0a72d9c82e6a6a1287914c67838942bfa2dd8b43e')
A05 = dict(day='e2db20ceaa2a913e58735745cab4a19652ff0510693b67ff4f1bb6759e180601',
           night='346068b38cf1fa9ee37022d71f001be5829eeec9737e183011fed147a8200ca8',
           sync='b29c4861e2cb5ca4ac8aaf97bdd58bf90d51bc3c49cdc4da51fce949ed61f38d')
DAY_SLOTS = {1:29,4:30,6:34,51:18,62:12}
GROUND = '9742d1f57a011b392f408067a20bf93900d66c089894a179b897d2d19e1f56fc'


def _check(condition, reason):
    if not condition:
        raise ValueError(reason)


def _input(blob, key, fingerprints):
    _check(key in fingerprints and sha256(blob).hexdigest()==fingerprints[key],
           'Expected the original Fern MOD for this area and lighting variant')


def _checked(blob, output, allowed, key, stats):
    diff=np.frombuffer(blob,'u1')!=np.frombuffer(output,'u1')
    _check(not np.any(diff & ~allowed),'Unexpected bytes changed')
    _check(bool(np.any(diff))==(key!='sync'),'Expected a byte-identical Sync model only')
    stats.update(variant=key,changed_bytes=int(diff.sum()),source=sha256(blob).hexdigest(),
                 result=sha256(output).hexdigest())
    return bytes(output),stats


def patch(blob,key):
    """Return the A01 bytes and Eaves statistics. Never touch the walking surface."""
    _input(blob,key,A01)
    from field import mod
    from ridgeway_eaves import PROFILE
    from canopy_pass import _read, _unit
    m=mod.parse(blob)
    first=63 if key=='day' else 72
    out=bytearray(blob)
    allowed=np.zeros(len(blob),bool)
    posts={pos:height for a,b,c,d in PROFILE for pos,height in ((a,b),(c,d))}
    _check(len(posts)==24,'Unexpected ridge profile')
    panels={}
    shapes=[]
    for rel in (3,10):
        slot=first+rel
        old,_,ix,offset,stride=_read(blob,m,slot)
        v,n,_,_,_=_read(out,m,slot)
        _check(len(v)==10800 and np.array_equal(ix.ravel(),np.arange(len(v))),
               'Unexpected ridge triangle layout')
        rounded=np.rint(old).astype(np.int32)
        mask=np.zeros(len(old),bool)
        for (x,y,z),dest in posts.items():
            selected=(rounded==[x,dest if key=='sync' else y,z]).all(1)
            _check(selected.sum()==6 and len(np.unique(old[selected],axis=0))==1,
                   f'Unmatched ridge post at {x}, {z}')
            mask|=selected
            if key!='sync':
                _check((old[selected,1]>dest).all(),'Ridge must be lowered')
                v[selected,1]=dest
        faces=ix[mask[ix].any(1)]
        before,after=old[faces],v[faces]
        a,b=_unit(before),_unit(after)
        align=(a*b).sum(1)
        _check(align.min()>0 and (after.min((0,1))>=old.min(0)).all()
               and (after.max((0,1))<=old.max(0)).all(),'Folded or out-of-bounds ridge')
        normals=np.rint(b*127).astype('i1')[:,None,:]
        if key!='sync':
            n[faces]=normals
            allowed[offset+stride*np.flatnonzero(mask)[:,None]+np.arange(4,8)]=True
            allowed[offset+stride*faces[:,:,None]+np.arange(12,15)]=True
        _check(np.all(n[faces]==normals),'Unexpected repaired slope normal')
        shapes.append(after)
        panels[str(slot)]=dict(checked_faces=len(faces),checked_vertices=int(mask.sum()),
                                minimum_normal_dot=round(float(align.min()),6))
    _check(np.array_equal(shapes[0],shapes[1][:,::-1]),'Unmatched reverse winding')
    # The raised ledge lies outside the fern verge and slope overlays.
    for rel in (49,51):
        v,*_=_read(blob,m,first+rel)
        xz=np.rint(v[:,[0,2]]).astype(int)
        _check(not any(((xz[:,0]==x)&(xz[:,1]==z)).any() for x,_,z in posts),
               'A Fern overlay also uses the ridge')
    return _checked(blob,out,allowed,key,dict(panels=panels,changed_posts=0 if key=='sync' else len(posts)))


@lru_cache(maxsize=2)
def _landing(key):
    from field import ROOT
    from verify_cairn_camp import ground
    from ridgeway_five import _near
    floor,digest=ground(ROOT/('fern-field-'+key))
    _check(digest==GROUND,'Unexpected common collision data')
    return floor[_near(floor)]


def patch_area5(blob,key):
    """Repeat Arbor using actual g00 heights, preserving the root lip and seam."""
    _input(blob,key,A05)
    if key=='sync':
        return blob,dict(variant=key,changed_bytes=0,changed_posts=0,changed_faces={},
                         source=A05[key],result=A05[key],envelopes=[])
    from field import mod,origins
    from ridgeway_arbor import PATCH, SHARED, faces, height
    from ridgeway_five import _near
    local=lambda slot: DAY_SLOTS[slot] if key=='day' else slot
    floor=_landing(key)
    model=mod.parse(blob)
    old_faces={i:faces(model,i) for i in range(model['meshes'])}
    targets={}
    for slot,indices in PATCH.items():
        for point in np.unique(old_faces[local(slot)][indices].reshape(-1,3),axis=0):
            y=height(floor,point)
            if point[1]-y>22:
                targets[tuple(point)]=y
    _check(len(targets)==49,'Unexpected number of raised landing corners')
    lip=old_faces[local(1)][39,1]
    _check(tuple(np.rint(lip))==(32876,1159,-11235),'Unrecognized root edge')
    targets[tuple(lip)]=height(floor,lip)+45.
    # Preserve the shared near-collinear 1/37 - 6/22 connector under the same
    # interpolation. The day counterparts are 29/37 and 34/22.
    a,b,c=old_faces[local(6)][22]
    t=(c[0]-a[0])/(b[0]-a[0])
    _check(0<t<1 and np.linalg.norm(c-(a+t*(b-a)))<.001,'Unexpected root connector')
    targets[tuple(c)]=(1-t)*targets[tuple(a)]+t*b[1]
    _check(len(targets)==51,'Incomplete landing')
    out=bytearray(blob)
    allowed=np.zeros(len(blob),bool)
    seen=set()
    slots=set(map(local,SHARED))
    for i,q in enumerate(model['mesh_list']):
        tri=old_faces[i]
        if not _near(tri).any():
            continue
        active=set(map(tuple,tri.reshape(-1,3))).intersection(targets)
        if not active:
            continue
        _check(i in slots,'Unexpected welded landing material')
        stride=q['stride']
        off=model['offsets']['vb']+q['streamOff']+stride*q['vertexStart']
        v=np.ndarray((q['numVertices'],3),'<f4',buffer=out,offset=off,strides=(stride,4))
        for j,pt in enumerate(v.astype(float)+origins[5]):
            k=tuple(pt)
            if k in active:
                v[j,1]=targets[k]-origins[5,1]
                seen.add(k)
                allowed[off+j*stride+4:off+j*stride+8]=True
    _check(seen==set(targets),'Missing welded landing corner')
    change={}
    envelopes=[]
    after=mod.parse(out)
    for slot in SHARED:
        i=local(slot)
        old,new=old_faces[i],faces(after,i)
        moved=np.any(old!=new,axis=(1,2))
        _check(np.array_equal(old[:,:,[0,2]],new[:,:,[0,2]]) and (new[:,:,1]<=old[:,:,1]).all(),
               'Changed landing footprint or raised a vertex')
        expected=np.array([targets.get(tuple(p),p[1]) for p in old.reshape(-1,3)])
        _check(np.max(abs(new[:,:,1].ravel()-expected))<.001,'Incomplete landing seam')
        change[str(i)]=int(moved.sum())
        # Expand only the two envelopes where an old minimum no longer
        # contains the repaired lip. Keep the prior bounds in the union.
        if new[:,:,1].min()<old[:,:,1].min()-.01:
            _check(slot in (1,6),'Unexpected envelope change')
            bounds=np.vstack([old.reshape(-1,3),new.reshape(-1,3)])-origins[5]
            lo,hi=bounds.min(0),bounds.max(0)
            env=model['envelopes_off']+144*i
            struct.pack_into('<4f3f4x3f4x',out,env+16,*((lo+hi)*.5),np.linalg.norm(hi-lo)*.5,*lo,*hi)
            struct.pack_into('<3f',out,env+128,*((hi-lo)*.5))
            for start,end in ((16,44),(48,60),(128,140)):
                allowed[env+start:env+end]=True
            envelopes.append(i)
    _check(list(change.values())==[6,36,5,55,5] and envelopes==[local(1),local(6)],
           'Unexpected Arbor coverage')
    if key=='night':
        _check(sha256(out).hexdigest()==A05['sync'],'Night Arbor result differs from Sync')
    return _checked(blob,out,allowed,key,dict(changed_posts=len(targets),changed_faces=change,
                    envelopes=envelopes,collision=GROUND,max_drop=round(float(max(k[1]-v for k,v in targets.items())),3)))
