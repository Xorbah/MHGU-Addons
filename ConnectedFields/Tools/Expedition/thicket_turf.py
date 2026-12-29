"""Soften the close western grass on the final Meadow rooms.

The native grd01_BM material uses source-alpha blending, tests depth and
does not write it. Two ordered samples of that same material can therefore
share one draw. The game texture, shaders and physical floor stay intact.
"""
from hashlib import sha256
import struct

import numpy as np

from sylvan_west import _Room, _axes, _height


PINS={
    'day':('adeca12794457103f13a4a9926e4f96bdc53d8f61792c5e2e02a0dc6f0eddd49',
           'a59679775096a5a5c9427dfd8308508b3d5fc99366f9b847f9ad9df11f9519af'),
    'night':('eef8f65b73675bfd0e0973c4ee340780b313fbd228766e4f2640f75b5d6ec1e8',
             '87e69230bc08cdb7c11dcc877e7edad7681d8537d85b28024d75054e823a273d'),
    'sync':('84ce9164a8c4c9d52a960ddced483acca72df4abd6b1ad4a5815b7632d38c25f',
            '87e69230bc08cdb7c11dcc877e7edad7681d8537d85b28024d75054e823a273d')}
TEXELS=256.
OFFSET=np.array([.625,.625])


def _check(ok,why):
    if not ok:
        raise ValueError('Thicket grass: '+why)


def split(opacity):
    """Equal sample weights, compensating the first pass for the second."""
    a=np.asarray(opacity,dtype=float)
    _check(np.isfinite(a).all() and (a>=0).all() and (a<=255).all(),'invalid opacity')
    last=np.rint(a*.5)
    first=np.rint((a-last)*255./(255.-last))
    return first.astype('u1'),last.astype('u1')


def _projection(room,night,p):
    from fern_paths import floor_uv
    # Recalculate the unrounded Meadow UVs from the same 21 native controls.
    # At U=-12 the half-float step is two texels. Shift by whole repeats
    # *before* packing so that both sub-texel samples remain distinct.
    controls=[]
    for j in ([23,26] if night else [44,46]):
        raw,v=room.rows(j)
        s,d=_axes(v)
        use=(s>-260)&(s<1290)&(d>-817)&(d<560)&(abs(v[:,1]-_height(d))<35.)
        controls.append((v[use],raw[use,16:20].copy().view('<f2').astype(float)))
    v,uv=(np.concatenate(t) for t in zip(*controls))
    _check(len(v)==21,'unexpected grass controls')
    delta=uv-floor_uv(v,416.,-np.pi/6)
    w=1./(1.+np.sum((p[:,None,[0,2]]-v[None,:,[0,2]])**2,axis=2))
    return floor_uv(p,416.,-np.pi/6)+(w@delta)/w.sum(1,keepdims=True)


def _filter(room,night,raw,p):
    from fern_paths import encode
    ideal=_projection(room,night,p)
    old=raw[:,16:20].copy().view('<f2').astype(float)
    _check(np.max(abs(old-ideal))*TEXELS<1.01,'unexpected Meadow texture phase')
    whole=np.rint((ideal.min(0)+ideal.max(0))*.5)
    out=np.stack([raw,raw])
    out[0,:,23],out[1,:,23]=split(raw[:,23])
    for part,sign in zip(out,(-1.,1.)):
        part[:,16:20]=encode(ideal-whole+sign*OFFSET/TEXELS,'<f2')
    samples=out[:,:,16:20].copy().view('<f2').astype(float)
    before=(old-ideal)*TEXELS
    after=(samples.mean(0)+whole-ideal)*TEXELS
    return out,dict(before_rms_texels=float(np.sqrt(np.mean(before**2))),
                    after_rms_texels=float(np.sqrt(np.mean(after**2))),
                    sample_spacing_texels=(np.median(samples[1]-samples[0],0)*TEXELS).tolist())


def _pack(a06,m,q,draws):
    # Only the final draw is extended. Reuse its existing envelope because
    # the second sample has identical positions, normals and winding.
    header=bytearray(a06[:m['offsets']['vb']])
    start=m['offsets']['meshes']+(m['meshes']-1)*48
    count=q['numVertices']
    offset=q['indexStart']*2
    old=np.frombuffer(m['ib'],'<u2',offset=offset).reshape(-1,4)
    _check(len(old)*4==q['numIndices']+1 and (old[:,3]==65535).all()
           and old[:,:3].max()==count-1 and len(m['vb'])==q['streamOff']+count*24,
           'grass must be the final triangle strip')
    more=old.copy()
    more[:,:3]+=count
    vb=m['vb'][:q['streamOff']]+draws.tobytes()
    ib=m['ib']+more.tobytes()
    struct.pack_into('<H',header,start+2,count*2)
    struct.pack_into('<I',header,start+28,old.size*2-1)
    struct.pack_into('<H',header,start+42,count*2-1)
    struct.pack_into('<II',header,12,m['vertices']+count,len(ib)//2)
    struct.pack_into('<I',header,24,len(vb))
    struct.pack_into('<II',header,56,len(header)+len(vb),len(header)+len(vb)+len(ib))
    return bytes(header)+vb+ib+a06[m['dataEnd']:]


def patch(a01,a06,key):
    """Return (unchanged A01, filtered A06, audit) from pinned Meadow MODs."""
    _check(key in PINS,'unknown lighting')
    _check((sha256(a01).hexdigest(),sha256(a06).hexdigest())==PINS[key],
           'expected the original Meadow rooms')
    from field import mod
    room=_Room(a06,6)
    m=room.source
    q=m['mesh_list'][-1]
    _check((q['numVertices'],q['stride'],q['alpha'],q['numIndices'])==(1797,24,3,13639)
           and m['material_names'][q['material']]=='XfBAW_1__m00_109','unknown grass draw')
    buf,p=room.rows(m['meshes']-1)
    draws,metrics=_filter(room,key!='day',buf,p)
    out=_pack(a06,m,q,draws)
    check=mod.parse(out)
    _check(check['mesh_list'][:-1]==m['mesh_list'][:-1]
           and check['vb'][q['streamOff']:]==draws.tobytes()
           and check['ib'].startswith(m['ib']),'changed an unrelated draw')
    return a01,out,dict(variant=key,material='grd01_BM',samples=2,draws=1,
                        vertices=2*len(p),faces=(q['numIndices']+1)//2,
                        added_bytes=len(out)-len(a06),**metrics)
