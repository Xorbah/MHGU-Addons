"""Append one native bloom batch to a packed Jurassic Frontier Area 11 MOD.

add_flowers(blob, anchors, night) accepts N by 3 world-space foot positions.
The caller chooses supported ground and camera-safe sites. No ARC, collision,
materials or texture streams are edited here. The packed Field11 SDL places
the local mesh at origins[11]. Its low mip chain is resident even when the
streamer is not requesting full detail for Area 11.
"""
from __future__ import annotations

import struct
import zlib

import numpy as np
from field import mod, origins


def _source(blob,night):
    model=mod.parse(blob)
    if (model['version'],model['bones'],model['groups'])!=(0xd4,0,1):
        raise ValueError('Expected a static GU Area 11 model with one group')
    if model['meshes']!=model['envCount'] or model['meshes']>=65535:
        raise ValueError('Expected one envelope per mesh and space for one more')
    q=model['mesh_list'][0 if night else 2]
    # The same material name is used for reeds in Area 1. Confirm the layout,
    # native atlas selection and topology before borrowing a template.
    if (model['material_names'][q['material']],q['material'],q['fmt'],q['stride'],
        q['alpha'],q['drawMode'],q['prim'],q['numVertices'],q['lod'],q['group'])!=(
        'XfBAW_1__m00_7',0 if night else 2,0x207d603b,24,2 if night else 1,0xe4c1,4,438,255,0):
        raise ValueError('Area 11 bloom template or lighting variant does not match')
    # The second native crossed pair has intact stem shading. Use its actual
    # four-vertex strips, UVs and vertex colours including all eight alpha bytes.
    first=q['vertexStart']+22
    ids=np.frombuffer(model['ib'],'<u2',q['numIndices'],q['indexStart']*2)
    pattern=np.array([first,first+1,first+2,first+3,65535,
                      first+4,first+5,first+6,first+7],dtype='<u2')
    if not np.any(np.all(np.lib.stride_tricks.sliding_window_view(ids,9)==pattern,axis=1)):
        raise ValueError('The source model lacks the original crossed flower strips')
    raw=np.frombuffer(model['vb'],'u1',8*24,q['streamOff']+first*24).reshape(8,24)
    uv=raw[:,16:20].copy().view('<f2')
    atlas=np.array([[.50390625,.48486328],[.9921875,.48486328],
                    [.50390625,.01065826],[.9921875,.01065826]]*2,dtype='<f2')
    if not np.array_equal(uv,atlas):
        raise ValueError('Unexpected native bloom UVs')
    return model,q,raw


def _instances(template,anchors):
    xyz=template[:,:12].copy().view('<f4').astype(float)
    base=xyz[[0,1,4,5]].mean(0)
    axis=xyz[[2,3,6,7]].mean(0)-base
    axis/=np.linalg.norm(axis)
    if not axis[1]>.5:
        raise ValueError('Invalid source bloom axis')
    # Remove the source bank tilt with a rigid rotation about the stem.
    # Retain the naturally offset corners around the base plane.
    x,y,z=np.cross(axis,[0.,1.,0.])
    k=np.array([[0.,-z,y],[z,0.,-x],[-y,x,0.]])
    upright=np.eye(3)+k+k@k/(1.+axis[1])
    p=(xyz-base)@upright.T
    p/=p[:,1].max()
    # Stable per anchor. Reordering or adding sites leaves existing poses fixed.
    keys=np.array([zlib.crc32(struct.pack('<3f',*a)) for a in anchors],dtype=np.uint32)
    angle=(keys&65535).astype(float)*(2*np.pi/65536.)
    height=55.+23.*(keys>>16).astype(float)/65535.
    cs,sn=np.cos(angle),np.sin(angle)
    rot=np.zeros((len(anchors),3,3))
    rot[:,0,0]=rot[:,2,2]=cs
    rot[:,0,2]=sn
    rot[:,2,0]=-sn
    rot[:,1,1]=1.
    world=anchors[:,None,:]+height[:,None,None]*(p@rot.transpose(0,2,1))
    local=(world-origins[11]).astype('<f4')
    if not np.isfinite(local).all() or np.max(abs(local.astype(float)+origins[11]-world))>.02:
        raise ValueError('Position cannot be represented at field precision')
    raw=np.tile(template,(len(anchors),1,1))
    raw[:,:,:12]=local.view('u1')
    # GU 0x207d603b stores one packed R10G10B10A2 normal and a single
    # half2 UV. Rotate directions as well as vertices. Keep the W bits.
    original=template[:,12:16].copy().view('<u4')[:,0]
    normal=np.stack([(original>>shift)&1023 for shift in (0,10,20)],1)/511.5-1.
    normal/=np.linalg.norm(normal,axis=1,keepdims=True)
    n=normal@(rot@upright).transpose(0,2,1)
    q=np.clip(np.rint((n+1.)*511.5),0,1023).astype('<u4')
    packed=q[:,:,0]|(q[:,:,1]<<10)|(q[:,:,2]<<20)|(original&0xc0000000)
    raw[:,:,12:16]=packed.copy().view('u1').reshape(len(anchors),8,4)
    return raw,local.reshape(-1,3).astype(float)


def _sphere(lo,hi):
    # Allow for the rounding of the float center and radius at large offsets.
    center=((lo+hi)*.5).astype('<f4').astype(float)
    return (*center,np.linalg.norm(np.maximum(hi-center,center-lo))+.02)


def add_flowers(blob:bytes,anchors,night:bool)->bytes:
    """Return one updated MOD. Empty input returns the original bytes."""
    if not isinstance(night,(bool,np.bool_)):
        raise TypeError('night must be a boolean')
    anchor=np.asarray(anchors,dtype=float)
    if anchor.shape==(0,) or anchor.shape==(0,3):
        return blob
    if anchor.ndim!=2 or anchor.shape[1]!=3 or not np.isfinite(anchor).all():
        raise ValueError('Expected an N by 3 array of finite world-space foot positions')
    if len(anchor)*8>65535:
        raise ValueError('Too many flower vertices for one mesh')
    model,source,template=_source(blob,night)
    raw,positions=_instances(template,anchor)
    count=len(positions)
    offsets=model['offsets']
    head=bytearray(blob[:offsets['meshes']])
    meshes=bytearray(blob[offsets['meshes']:model['envelopes_off']])
    envelopes=bytearray(blob[model['envelopes_off']:offsets['vb']])
    if len(meshes)!=model['meshes']*48 or len(envelopes)!=model['meshes']*144:
        raise ValueError('Unexpected mesh or envelope padding')
    vb=model['vb']+raw.tobytes()
    # Old packed strips can leave an odd count of index words. Preserve
    # every original index and align the new stream to a four-byte boundary.
    ib=model['ib']+b'\xff'*(-len(model['ib'])%4)
    cards=np.full((count//4,5),65535,dtype='<u2')
    cards[:,:4]=np.arange(count,dtype='<u2').reshape(-1,4)
    record=bytearray(source['raw'])
    struct.pack_into('<H',record,2,count)
    struct.pack_into('<II',record,12,0,len(model['vb']))
    struct.pack_into('<III',record,24,len(ib)//2,cards.size-1,0)
    struct.pack_into('<HHH',record,38,model['meshes']+1,0,count-1)
    meshes+=record
    ib+=cards.tobytes()
    lo,hi=positions.min(0),positions.max(0)
    envelopes+=struct.pack('<I12x4f8f16f4f',255,*_sphere(lo,hi),*lo,0.,*hi,0.,
                           *np.eye(4).ravel(),*((hi-lo)*.5),0.)
    # At VFCullLevel 2, a distant bloom must be represented in the mesh,
    # group and model bounds. Leave all original per-mesh bounds alone.
    bounds=np.asarray(model['aabb']).reshape(2,4)[:,:3]
    lo=np.minimum(lo,bounds[0])
    hi=np.maximum(hi,bounds[1])
    sphere=_sphere(lo,hi)
    struct.pack_into('<4f',head,64,*sphere)
    struct.pack_into('<3f',head,80,*lo)
    struct.pack_into('<3f',head,96,*hi)
    struct.pack_into('<4f',head,offsets['groups']+16,*sphere)
    vstart=len(head)+len(meshes)+len(envelopes)
    istart=vstart+len(vb)
    struct.pack_into('<H',head,8,model['meshes']+1)
    struct.pack_into('<II',head,12,model['vertices']+count,len(ib)//2)
    struct.pack_into('<I',head,24,len(vb))
    struct.pack_into('<III',head,52,vstart,istart,istart+len(ib))
    struct.pack_into('<I',head,128,model['envCount']+1)
    result=bytes(head+meshes+envelopes+vb+ib+blob[model['dataEnd']:])
    appended=mod.parse(result)
    mesh=appended['mesh_list'][-1]
    if (appended['meshes']!=model['meshes']+1 or appended['envCount']!=appended['meshes'] or
        appended['material_names']!=model['material_names'] or
        appended['mesh_list'][:-1]!=model['mesh_list'] or
        not appended['vb'].startswith(model['vb']) or not appended['ib'].startswith(model['ib']) or
        mesh['material']!=source['material'] or mesh['numIndices']!=10*len(anchor)-1 or
        appended['vb'][mesh['streamOff']:]!=raw.tobytes()):
        raise ValueError('Packed model did not round-trip')
    return result
