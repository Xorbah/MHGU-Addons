"""Generate the field classifier and the chart from the exported trail centerlines."""
import numpy as np


def region_segments(paths):
    rows=[]
    for route in paths:
        i,j=route['areas']
        p=np.array(route['points'])
        steps=np.diff(p,axis=0)
        lengths=np.linalg.norm(steps[:,[0,2]],axis=1)
        assert np.all(lengths>0)
        total=lengths.sum()
        along=0.
        for start,delta,length in zip(p,steps,lengths):
            # Compare projected distance with the midpoint in segment-local units.
            row=[*start,*delta,1./(length*length),(.5*total-along)/length,
                 (route['halfWidth']+160)**2,i,j]
            rows.append('{'+','.join('%.9g'%n for n in row)+'}')
            along+=length
    return ',\n'.join(rows)


def simplify(points,tolerance=5.):
    """Keep the visible bends within five chart units of the walked path."""
    vec=points[-1]-points[0]
    t=np.clip(((points-points[0])@vec)/(vec@vec),0,1)
    dist=np.linalg.norm(points-points[0]-t[:,None]*vec,axis=1)
    k=dist.argmax()
    if dist[k]<=tolerance:return points[[0,-1]]
    return np.vstack([simplify(points[:k+1],tolerance)[:-1],simplify(points[k:],tolerance)])


def chart_lines(nodes,paths):
    segments=[]
    owners=[]
    for index,route in enumerate(paths):
        i,j=route['areas']
        points=(np.array(route['points'])[:,[0,2]]-[35500,3500])*[.00303,.00286]
        # Camp's node is offset to make room for its icon.
        curve=nodes[[i,j]] if i==0 else simplify(np.vstack([nodes[i],points,nodes[j]]))
        for a,b in zip(curve,curve[1:]):
            segments.append('vec4(%.1f,%.1f,%.1f,%.1f)'%(*a,*b))
            owners.append(str(index))
    return len(segments),','.join(segments),','.join(owners)
