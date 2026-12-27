"""Visual transitions for the joined field. None of these surfaces add collision."""
from functools import lru_cache
import numpy as np
from field import links, path, nearest, NIGHT, VERGES, LANDING_PALETTE
from sightlines import obstructions


@lru_cache(None)
def joins(rooms):
    return np.array([q for edge in links(rooms) for q in path(*edge)[0][[0,-1]]])


def landing_weight(v,rooms):
    # Smoothly ease exposure over the last 1,600 units. Use 3D distance so
    # the low valley does not brighten a ridge directly above it.
    d2=np.full(len(v),1.e10)
    for q in joins(tuple(rooms)):
        delta=v-q
        d2=np.minimum(d2,np.einsum('ij,ij->i',delta,delta))
    t=np.clip(1-np.sqrt(d2)/1600.,0.,1.)
    return t*t*(3.-2.*t)


def blend_landing(v,rgb,rooms,native=False):
    """Smoothstep in the ground plane with separate falloff for stacked terrain."""
    result=rgb.astype(float)
    for (edge,end),(radius,road,ground) in LANDING_PALETTE.items():
        if not set(edge).issubset(rooms):continue
        delta=(v-path(*edge)[0][end])*[1.,3.,1.]
        t=np.clip(1.-np.linalg.norm(delta,axis=1)/radius,0.,1.)
        result*=1.+(t*t*(3.-2.*t))[:,None]*(np.asarray(ground if native else road)-1.)
    return np.rint(np.clip(result,0,255)).astype('u1')


def trail_colour(v,n,opts,rooms):
    # Dapple at two scales. Reduce the difference between native daylight
    # and the darker materials used for the sides and floor of each pass.
    x,y,z=v.T
    shade=54+5.5*np.sin(x/680.+z/1050.)+4.*np.cos(z/446.)+2.5*np.cos(x/205.-z/280.)
    if opts.get('bank'):
        shade*=.81+.16*np.maximum(n[:,1],0.)
    elif opts.get('stone'):
        shade*=.8+.23*np.maximum(n[:,1],0.)
    elif opts.get('lining'):
        shade*=.79
    elif opts.get('template') in (13,24):
        shade+=6.
    else:
        shade*=.87+.1*np.maximum(n[:,1],0.)
    weight=landing_weight(v,rooms)
    shade=shade*(1.-.52*weight)+.52*weight*(65. if opts.get('template') in (13,24) else 54.)
    # The night shader already supplies moonlight. Match the native cool vertex tint.
    tint=[.92,.97,1.] if NIGHT else [1.,.985,.947]
    base=np.rint(np.clip(shade[:,None]*tint,24,84)).astype('u1')
    return blend_landing(v,base,rooms) if opts.get('template') in (13,24) else base


def bed_lining(tri,rooms):
    """Bury protruding underlay at the fork without cutting holes in its neighbours."""
    if not len(tri):return tri
    for edge in VERGES:
        if set(edge).issubset(rooms):tri=lower_underlay(tri,rooms,edge)
    return tri


def lower_underlay(tri,rooms,edge):
    # A long face can span several changes of grade. Test complete faces,
    # then move each shared corner once, including copies in adjacent faces.
    hit=obstructions(tri,rooms,'verge',edge)
    if not hit.any():return tri
    pts,index=np.unique(tri.reshape(-1,3),axis=0,return_inverse=True)
    index=index.reshape(-1,3)
    lane,_=path(*edge)
    for step in range(6):
        corners=np.unique(index[hit])
        _,y,_,_=nearest(pts[corners],lane)
        pts[corners,1]=np.minimum(pts[corners,1],y-46.-step*50.)
        result=pts[index]
        hit=obstructions(result,rooms,'verge',edge)
        if not hit.any():return result
    raise ValueError(f'Underlay still crosses {edge}')


def shelter_faces(tri,rooms):
    """Lower projecting ledges in tight turns, keeping adjacent vertices welded."""
    # On a hairpin the outside rim of one section can run across the next.
    # Pull just the upper shelf down to the bench, preserving side continuity.
    bad=obstructions(tri,rooms,'shoulder')
    if not bad.any():return tri
    pts,inv=np.unique(tri.reshape(-1,3),axis=0,return_inverse=True)
    affected=np.unique(inv.reshape(-1,3)[bad])
    q=pts[affected].copy()
    for lane in links(rooms):
        route,width=path(*lane)
        d,h,s,length=nearest(q,route)
        active=(d<width+1030.)&(q[:,1]>h+64.)&(q[:,1]<h+3000.)
        q[active,1]=np.minimum(q[active,1],h[active]+61.)
    pts[affected]=q
    return pts[inv.reshape(-1,3)]


def shelter_rocks(tri,rooms):
    # A whole rock is 40 faces. Never leave a cut stone hovering in a pass.
    bad=obstructions(tri,rooms,'shoulder')
    return tri[~np.repeat(bad.reshape(-1,40).any(1),40)]


def skirt(deck,rooms):
    """Close the underside of the joints where native floor triangles were split."""
    panels=deck.reshape(-1,2,3,3)
    rows=panels[:,0,[2,0]]
    ends=panels[:,1,[1,0]]
    def spread(side):
        middle=side.mean(1)[:,None,:]
        wing=side-middle
        edge=side+wing/np.maximum(np.linalg.norm(wing,axis=2)[:,:,None],1.)*930.
        return np.stack([side-[0,9,0],edge-[0,240,0],edge-[0,1240,0]],axis=2)
    a,b=spread(rows),spread(ends)
    spans=[]
    for side in range(2):
        for level in range(2):
            x,y=a[:,side,level],b[:,side,level]
            u,v=a[:,side,level+1],b[:,side,level+1]
            part=np.stack([x,y,u,u,y,v],axis=1).reshape(-1,3,3)
            spans.append(part if side==0 else part[:,::-1])
    tri=np.concatenate(spans)
    tri=tri[~obstructions(tri,rooms,'shoulder')]
    for k in range(0,len(tri),4400):
        xyz=tri[k:k+4400]
        xyz=np.concatenate([xyz,xyz[:,::-1]])
        v=xyz.reshape(-1,3)
        uv=np.stack([v[:,0]+v[:,1]*.21,v[:,2]-v[:,1]*.7],axis=1)/690
        yield (v,np.tile([0.,1.,0.],(len(v),1)),uv,np.arange(len(v)).reshape(-1,3),
               dict(slot=2,template=56,lining=True))
