"""Clear native backdrop geometry from the trail and third-person camera."""
from functools import lru_cache
import numpy as np
from field import NIGHT, SKY

# Single sky and distant horizon for the entire connected field.
def backdrop(area,mesh):
    return area==0 and mesh in SKY


def triangle_box(tri,half):
    """Exact separating axes test, including corners of long triangles."""
    hit=(tri.min(1)<=half).all(1)&(tri.max(1)>=-half).all(1)
    edges=np.roll(tri,-1,axis=1)-tri
    def overlap(axis):
        bound=np.abs(axis)@half
        proj=np.einsum('ijk,ik->ij',tri,axis)
        return (proj.min(1)<=bound)&(proj.max(1)>=-bound)
    hit&=overlap(np.cross(edges[:,0],edges[:,1]))
    for edge in edges.transpose(1,0,2):
        for normal in np.eye(3):
            hit&=overlap(np.cross(edge,normal))
    return hit


@lru_cache(None)
def corridors(rooms,zone='camera',edge=None):
    from field import path,links,VERGES
    segments=[]
    for u,v in links(rooms):
        if edge is not None and (u,v)!=edge:continue
        if zone=='verge' and (u,v) not in VERGES:continue
        points,width=path(u,v)
        lengths=np.linalg.norm(np.diff(points[:,[0,2]],axis=0),axis=1)
        along=0.
        # Protect the camera through the two landings as well as the taller
        # approach to a bend. The bedding pass covers only the interior.
        inset,bottom,top,pad={
            'camera': (400.,90.,1560.,360.),
            'landing': (0.,165.,2080.,245.),
            'surface': (560.,-12.,165.,65.),
            # Grass and its translucent copy pierce the low bench at the
            # eastern fork. Leave the native floor intact at both landings.
            'verge': VERGES.get((u,v)),
            'shoulder': (0.,205.,1730.,130.),
        }[zone]
        for a,b,length in zip(points,points[1:],lengths):
            f=(b-a)/length
            lo=max(0.,inset-along)
            hi=min(length,lengths.sum()-along-inset)
            along+=length
            if hi<=lo:continue
            # The vertical coordinate is relative to the sloping deck.
            basis=np.array([[f[0],0,f[2]],[-f[1]*f[0],1,-f[1]*f[2]],[-f[2],0,f[0]]])
            half=np.array([.5*(hi-lo)+35.,.5*(top-bottom),width+pad])
            center=a+.5*(lo+hi)*f+[0.,.5*(top+bottom),0.]
            extent=np.abs(np.linalg.inv(basis))@half
            segments.append((center-extent,center+extent,center,basis,half))
    return tuple(np.stack(x) for x in zip(*segments))


def obstructions(tri,rooms,zone='camera',edge=None):
    out=np.zeros(len(tri),bool)
    if not len(tri):return out
    rows=corridors(tuple(rooms),zone,edge)
    if not rows:return out
    low,high,center,basis,half=rows
    lo=tri.min(1);hi=tri.max(1)
    candidates=((low<=hi.max(0))&(high>=lo.min(0))).all(1)
    for k in np.flatnonzero(candidates):
        ix=np.flatnonzero(~out&((lo<=high[k])&(hi>=low[k])).all(1))
        if len(ix):
            local=(tri[ix]-center[k])@basis[k].T
            out[ix]=triangle_box(local,half[k])
    return out


def clear_cut(tri,rooms,ground=True):
    result=obstructions(tri,rooms)
    for zone in (('landing','surface','verge') if ground else ('landing',)):
        rest=np.flatnonzero(~result)
        result[rest]=obstructions(tri[rest],rooms,zone)
    return result


def high_islands(tri,area):
    """Return disconnected overhead fragments, preserving connected cliffs and tree trunks."""
    from field import origins
    reject=np.zeros(len(tri),bool)
    if not len(tri):return reject
    # Test each connected part, never the individual triangles on a high ridge.
    # Positions are snapped only for adjacency across UV seams, never for rendering.
    y=tri[:,:,1].min(1)-origins[area,1]
    if y.max()<1550:return reject
    _,keys=np.unique(np.rint(tri.reshape(-1,3)/2.).astype(np.int32),axis=0,return_inverse=True)
    keys=keys.reshape(-1,3)
    groups=np.arange(int(keys.max())+1)
    # Components share a vertex. Propagate the lowest vertex ID in both directions.
    while True:
        root=groups[keys].min(1)
        if (groups[keys]==root[:,None]).all():break
        np.minimum.at(groups,keys,root[:,None])
        groups=groups[groups]
    low=np.full(len(groups),np.inf)
    np.minimum.at(low,root,y)
    # Distant billboard remnants and canopy scraps no longer have a grounded
    # part after the stock scenery was cropped to fit its neighbours.
    return low[root]>1550.


def trim_native(tri,keep,area,mesh,rooms):
    from field import origins
    # The old camp bridge leads to the deleted room exit. Its timber and
    # suspended beams get sliced in half by the new downhill passage.
    if area==0 and mesh==(58 if NIGHT else 45):return np.zeros(len(tri),bool)
    if area==0 and mesh==(42 if NIGHT else 54):
        keep&=(tri[:,:,1].max(1)<915)|(tri[:,:,0].max(1)<-3650)
    # One sky dome serves all 12 areas. The old Area 1 layer used to
    # overlap the camp dome in a straight diagonal above Area 2.
    cut=(11,22,40,44,45,67) if NIGHT else (17,25,27,28,29,53,54,55,56)
    if area==1 and mesh in cut:return np.zeros(len(tri),bool)
    if backdrop(area,mesh):
        # A backdrop that cuts into a trail is never allowed to obscure play.
        keep&=~clear_cut(tri,rooms)
        return keep
    base=origins[area]
    if area==0:base=np.array([-2850.,430.,8900.])
    radius=6000 if area==0 else 12100 if area==6 else 9300
    rel=tri-base
    distance2=np.sum(rel[:,:,[0,2]]**2,axis=2)
    keep&=(distance2.mean(1)<radius**2)&(distance2.max(1)<(radius+1750)**2)
    keep&=(rel[:,:,1].min(1)>-4600)&(rel[:,:,1].max(1)<9100)
    # Avoid detached overhead pieces left behind after cutting a billboard.
    keep&=~((rel[:,:,1].min(1)>2700)&(distance2.max(1)>(radius-700)**2))
    selected=np.flatnonzero(keep)
    keep[selected[clear_cut(tri[selected],rooms)]]=False
    selected=np.flatnonzero(keep)
    keep[selected[high_islands(tri[selected],area)]]=False
    return keep
