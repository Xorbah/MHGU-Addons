"""Feather trail joins against the exported floor, independently of collision."""
import numpy as np
from field import LANDING_DETAIL, LANDING_SOIL, entries, STAGE, MOD, mod, model_name, origins, path
from check_views import scene_faces


def soften_detail(points,alpha,name,area,rooms):
    for (edge,end),(material,offset,inner,outer) in LANDING_DETAIL.items():
        if name!=material or area!=edge[end] or not set(edge).issubset(rooms):continue
        lane,_=path(*edge)
        delta=lane[1 if end==0 else -2]-lane[end]
        center=lane[end]+delta*(offset/np.linalg.norm(delta))
        r=np.linalg.norm((points-center)*[1.,5.,1.],axis=1)
        x=np.clip((r-inner)/(outer-inner),0.,1.)
        alpha[:]=np.rint(alpha*x*x*(3.-2.*x))


def project(points, faces, reference, limit):
    """Highest supported plane near the deck. Reject cliffs and stacked floors."""
    result=np.full(len(points),-np.inf)
    for a,b,c in faces:
        u=b-a
        v=c-a
        normal=np.cross(u,v)
        if abs(normal[1])<max(.01,.80*np.linalg.norm(normal)):continue
        x,z=(points-a[[0,2]]).T
        r=(z*v[0]-x*v[2])/normal[1]
        s=(x*u[2]-z*u[0])/normal[1]
        y=a[1]+r*u[1]+s*v[1]
        hit=(r>=-1e-6)&(s>=-1e-6)&(r+s<=1.000001)&(abs(y-reference)<=limit)
        result[hit]=np.maximum(result[hit],y[hit])
    return result


def patch(deck, native, edge, end, extent):
    length,span,lift,runout=extent
    lane,_=path(*edge)
    anchor=lane[end]
    inward=lane[1 if end==0 else -2]-anchor
    inward/=np.linalg.norm(inward[[0,2]])
    side=np.array([-inward[2],0.,inward[0]])
    s,t=np.meshgrid(np.linspace(-runout,length,1+int((length+runout)/24)),
                    np.linspace(-span,span,1+int(span/24)))
    row=s.shape[1]
    start=np.arange(s.size).reshape(s.shape)[:-1,:-1].ravel()
    ids=(start[:,None,None]+np.array([[0,row,1],[1,row,row+1]])).reshape(-1,3)
    s=s.ravel()
    t=t.ravel()
    points=anchor+s[:,None]*inward+t[:,None]*side
    xy=points[:,[0,2]]
    def nearby(tri):
        return tri[(tri.min(1)<=points.max(0)+[0,55,0]).all(1)&
                   (tri.max(1)>=points.min(0)-[0,55,0]).all(1)]
    floor=project(xy,nearby(deck),points[:,1],45.)
    assert np.isfinite(floor[s>25]).all(), 'keep the soil approach on the walking deck'
    # The far end fades out on the native floor itself. Never extend a
    # triangle over empty space or up onto the next ledge.
    base=np.where(np.isfinite(floor),floor,anchor[1])
    room=project(xy,nearby(native),base,lift)
    high=np.maximum(floor,room)
    valid=np.isfinite(high)
    mask=valid.reshape(-1,row)
    edge_mask=~mask.copy()
    for axis in (edge_mask,edge_mask.T):
        axis[1:]|=axis[:-1].copy()
        axis[:-1]|=axis[1:].copy()
    ids=ids[valid[ids].all(1)]
    points[:,1]=np.where(valid,high,base)+2.2
    # Round the small step where native faces stop between grid points.
    # A one-cell overlap keeps a diagonal edge from piercing the blend.
    y=points[:,1].reshape(-1,row)
    source=y.copy()
    for axis,src in ((y,source),(y.T,source.T)):
        axis[1:]=np.maximum(axis[1:],src[:-1]-1.5)
        axis[:-1]=np.maximum(axis[:-1],src[1:]-1.5)
    points[:,1]=np.minimum(points[:,1],np.where(valid,high,base)+12.)

    # Do not bridge a sudden step with an upright face. Draw into the
    # higher bank where the opaque floor ends along a diagonal.
    y=points[:,1].reshape(-1,row)
    for _ in range(2):
        for axis in (y,y.T):
            axis[1:]=np.minimum(axis[1:],axis[:-1]+15.)
            axis[:-1]=np.minimum(axis[:-1],axis[1:]+15.)
    assert np.all(points[valid,1]>floor[valid])
    # Fade into both surfaces and break up the silhouette at the shoulders.
    def smooth(x):
        u=np.clip(x,0,1)
        return u*u*(3.-2.*u)
    d=s+32.*np.sin(t/89.)+18.*np.cos(t/46.+s/104.)
    opacity=smooth((d+runout-60.)/425.)*smooth((length-45.-d)/325.)*smooth((span-abs(t))/175.)
    opacity=np.rint(245*opacity).astype('u1')
    opacity[(s<=-runout+.01)|(s>=length-.01)|edge_mask.ravel()]=0
    ids=ids[opacity[ids].max(1)>0]
    tri=points[ids]
    normals=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
    normals/=np.linalg.norm(normals,axis=1)[:,None]
    assert normals[:,1].min()>.62, 'unsuitable grade for a soil transition'
    uv=np.column_stack((s,t))/525.
    v=tri.reshape(-1,3)
    return (v,np.repeat(normals,3,axis=0),uv[ids.ravel()],np.arange(len(v)).reshape(-1,3),
            dict(slot=1,template=13,soil=True,opacity=opacity[ids.ravel()]))


def transitions(deck,rooms):
    from build import cut_model
    for (edge,end),extent in LANDING_SOIL.items():
        if not set(edge).issubset(rooms):continue
        area=edge[end]
        blob=next(b for n,t,b in entries(STAGE/f'a{area:02}.arc') if t==MOD and n.endswith(model_name(area)))
        model=mod.parse(cut_model(blob,area,rooms))
        solid=[mesh for mesh in model['mesh_list'] if mesh['alpha']==0]
        native=scene_faces(dict(model,mesh_list=solid),0)+origins[area]
        yield patch(deck,native,edge,end,extent)
