"""Closed visual rock outcrops for cropped cliff ends. Never trim individual faces."""
import numpy as np
from field import OUTCROPS,links
from sightlines import obstructions


def rock(center,extent,seed):
    # Each ring has the same ordered angles. Stitch adjacent rings and cap
    # both ends, including the bottom in case a distant view sees beneath it.
    x,y,z=center
    w,h,d=extent
    rng=np.random.default_rng(seed)
    count=13
    a=(np.arange(count)+rng.uniform(-.18,.18,count))*2*np.pi/count
    axis=np.column_stack([np.cos(a),np.sin(a)])
    radius=rng.uniform(.83,1.03,(count,1))
    rings=[]
    for i,(elevation,width,shift) in enumerate([(-.8,.78,0.),(-.1,1.,0.),(.32,.95,.04),
                                               (.65,.78,.12),(.84,.59,.17),(.97,.31,.21)]):
        plane=axis*radius*width*rng.uniform(.9,1.09,(count,1))
        heights=elevation+rng.uniform(-.065,.065,count)
        rings.append(np.column_stack([x+w*(plane[:,0]+shift),y+heights*h,z+d*plane[:,1]]))
    faces=[]
    for a,b in zip(rings,rings[1:]):
        for j in range(count):
            k=(j+1)%count
            faces.extend([[a[j],b[j],a[k]],[a[k],b[j],b[k]]])
    for j in range(count):
        k=(j+1)%count
        faces.extend([[rings[0].mean(0),rings[0][j],rings[0][k]],
                      [rings[-1].mean(0),rings[-1][k],rings[-1][j]]])
    return np.asarray(faces)


def outcrops(rooms):
    edges=set(links(rooms))
    for edge,parts in OUTCROPS.items():
        if edge not in edges:continue
        tri=np.concatenate([rock(*part) for part in parts])
        for zone in ('camera','landing','shoulder','surface','verge'):
            hit=obstructions(tri,rooms,zone)
            if hit.any():raise ValueError(f'Outcrop {edge} intersects {zone}: {int(hit.sum())} faces')
        normal=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
        normal/=np.linalg.norm(normal,axis=1)[:,None]
        # Project on the dominant plane and retain native stone scale.
        use=np.argmax(abs(normal),axis=1)
        uv=np.stack([np.where((use==0)[:,None],tri[:,:,2],tri[:,:,0]),
                     np.where((use==1)[:,None],tri[:,:,2],-tri[:,:,1])],axis=2)/790.
        v=tri.reshape(-1,3)
        yield v,np.repeat(normal,3,axis=0),uv.reshape(-1,2),np.arange(len(v)).reshape(-1,3),dict(slot=2,template=56,bank=True,outcrop=edge)
