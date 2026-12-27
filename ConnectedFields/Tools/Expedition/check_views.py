"""Count the native triangles that intersect a sloped trail camera corridor."""
from field import ROOMS, MOD, entries, mod, links, model_name
from sightlines import obstructions
import numpy as np

def scene_faces(model,extra):
    meshes=model['mesh_list']
    if extra:meshes=meshes[:-extra]
    chunks=[]
    for mesh in meshes:
        v=np.ndarray((mesh['numVertices'],3),'<f4',buffer=model['vb'],
                     offset=mesh['streamOff']+mesh['stride']*mesh['vertexStart'],strides=(mesh['stride'],4))
        ids=np.frombuffer(model['ib'],'<u2',count=mesh['numIndices'],offset=2*mesh['indexStart'])
        strips=np.lib.stride_tricks.sliding_window_view(ids,3)
        x,y,z=strips.T
        use=(strips.max(axis=1)<65535)&(x!=y)&(x!=z)&(y!=z)
        chunks.append(v[strips[use].astype(int)-mesh['vertexStart']])
    return np.concatenate(chunks)

def check_views(data,geo):
    from field import ROOMS, origins
    rooms=list(ROOMS)
    assert len(links(rooms))==18
    report=[]
    for area in rooms:
        m=mod.parse(next(b for n,t,b in data if t==MOD and n.endswith(model_name(area))))
        tri=scene_faces(m,len(geo) if area==1 else 0)+origins[area]
        blocked=obstructions(tri,rooms)
        report.append(dict(area=area,triangles=len(tri),intrusions=int(blocked.sum())))
    return report
