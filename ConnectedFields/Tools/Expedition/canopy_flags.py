"""Remove only the eleven strip triangles identified in the Ridge37 camera.

Input is the original Fern Area 3 visual MOD. The native terrain and collision
archives are separate. No vertex, bound, material or strip offset is rewritten.
"""
from hashlib import sha256
import struct

import numpy as np


DAY='1912f82f76f2772ad7954c33aa219d01b691180f3f9051e598feda31307d7ed4'
NIGHT='306fce38c31e0e2f57c701a5a4f582b4fea2acbf4b213e01b8f9124f914c0597'
PINS={'day':DAY,'night':NIGHT,'sync':NIGHT}
# Decoded face numbers in the original model, not indices into the source ARC.
REMNANTS={3:(297,371,372,373,374,375,376,377,745,781),21:(70,)}
MATERIALS={3:'XfB_W_0__m00_15',21:'XfBAW_1__m00_74'}


def _require(ok,reason):
    if not ok:
        raise ValueError(reason)


def patch(blob,key):
    """Collapse independent three-index strips. Return the model and checked counts."""
    _require(key in PINS and sha256(blob).hexdigest()==PINS[key],
             'Expected the original Fern Area 3 MOD for the chosen lighting')
    from field import mod
    from canopy_sightlines import strip_faces
    model=mod.parse(blob)
    out=bytearray(blob)
    offsets=[]
    original={}
    for slot,faces in REMNANTS.items():
        q=model['mesh_list'][slot]
        tri=original[slot]=strip_faces(model,q)
        _require(model['material_names'][q['material']]==MATERIALS[slot]
                 and len(tri)==(1728 if slot==3 else 74)
                 and q['numIndices']==4*len(tri)-1,'Changed Area 3 material or topology')
        start=model['offsets']['ib']+2*q['indexStart']
        indices=np.frombuffer(blob,'<u2',count=q['numIndices'],offset=start)
        _require((indices[3::4]==65535).all(),'Expected a restart between all triangles')
        for face in faces:
            # Duplicate the first corner into the second. The two adjacent
            # strips retain their original restarts, orientation and ordinals.
            offset=start+8*face+2
            struct.pack_into('<H',out,offset,int(indices[4*face]))
            offsets.append(offset)
    _require(np.array_equal(original[3][297],original[21][70]),'Mismatched translucent companion')
    diff=np.flatnonzero(np.frombuffer(blob,'u1')!=np.frombuffer(out,'u1'))
    _require(len(offsets)==11 and set(map(int,diff))<=set(offsets+[i+1 for i in offsets]),
             'Changed a protected byte')
    fixed=bytes(out)
    after=mod.parse(fixed)
    _require(after['vb']==model['vb'] and after['mesh_list']==model['mesh_list'],
             'Unexpected mesh or vertex changes')
    counts={}
    for slot,(a,b) in enumerate(zip(model['mesh_list'],after['mesh_list'],strict=True)):
        keep=strip_faces(model,a)
        if slot in REMNANTS:
            keep=np.delete(keep,REMNANTS[slot],axis=0)
            counts[str(slot)]=dict(removed=list(REMNANTS[slot]),surviving=len(keep))
        _require(np.array_equal(keep,strip_faces(after,b)),
                 f'Unexpected geometry or winding change in Area 3 mesh {slot}')
    return fixed,dict(variant=key,source=PINS[key],result=sha256(fixed).hexdigest(),
                      changed_bytes=len(diff),removed_faces=len(offsets),meshes=counts,
                      checked_meshes=model['meshes'])
