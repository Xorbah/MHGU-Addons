"""Local vertex light adjustments for exposed native surfaces at a trail bend."""
import numpy as np
from field import NIGHT, origins

# Select a named native material, not a mesh slot. Day and night reorder them.
# Coordinates refer to the joined field. Keep the transition inside the original
# bank and away from the playable, sunlit centre of the destination clearing.
# edge, room, material, centre, half extents, falloff width, RGB multipliers
BANKS=tuple(
    ((1,6),6,name,(4450.,-210.,-14700.),(1380.,480.,930.),780.,
     (.16,.14,.18) if NIGHT else (.066,.055,.095))
    for name in ('XfB_W_0__m00_95','XfB_W_0__m00_36','XfBAW_1__m00_1')
)


def shade_bank(blob,model,mesh,area,rooms):
    """Feather only the baked RGB lanes. Leave alpha and packed normals intact."""
    stride=mesh['stride']
    if (mesh['alpha'],mesh['fmt'],stride) not in ((0,0x49b4f02d,28),(2,0x207d603b,24)):return 0
    name=model['material_names'][mesh['material']]
    changed=0
    for edge,room,material,center,half,fade,tint in BANKS:
        if area!=room or name!=material or not set(edge).issubset(rooms):continue
        start=model['offsets']['vb']+mesh['streamOff']+mesh['vertexStart']*stride
        shape=(mesh['numVertices'],3)
        xyz=np.ndarray(shape,'<f4',buffer=blob,offset=start,strides=(stride,4))+origins[area]
        rgb=np.ndarray(shape,'u1',buffer=blob,offset=start+stride-4,strides=(stride,1))
        distance=np.linalg.norm(np.maximum(0.,np.abs(xyz-center)-half),axis=1)
        t=np.clip(1.-distance/fade,0.,1.)
        w=(t*t*(3.-2.*t))[:,None]
        result=np.rint(rgb*(1.+w*(np.asarray(tint)-1.))).clip(0,255).astype('u1')
        changed+=int(np.any(result!=rgb,axis=1).sum())
        rgb[:]=result
    return changed
