"""Resolve duplicate native floors where a joined approach crosses another area.

Use the room-local ground groups and the actual deck edge. Never infer which
floor to cut from the collision group numbering of a previously packed map.
"""
import numpy as np

# Surveyed 6 -> 2 return. Area 2 background faces are invisible here.
# The envelope stops before the occupied part of either native clearing.
LIMITS = (13500., 18900., -5730., -1340.)
EDGE = (2, 6)
CAP_GROUPS = {2, 15, 16}  # Area 2, zero-based
LOW_GROUPS = {0, 2, 3}    # Area 6
EPS = 1.e-7


def side(poly, fn):
    """Clip to fn >= 0. Intersection vertices keep the original plane."""
    out=[]
    a=poly[-1]
    u=fn(a)
    for b in poly:
        v=fn(b)
        if (u>EPS and v< -EPS) or (u< -EPS and v>EPS):
            out.append(a+(b-a)*(u/(u-v)))
        if v>=-EPS:out.append(b)
        a,u=b,v
    return out if len(out)>=3 else []


def partition(poly, planes):
    pieces=[]
    for plane in planes:
        if len(poly)<3:break
        outside=side(poly,lambda p:-plane(p))
        if outside:pieces.append(outside)
        poly=side(poly,plane)
    return pieces,poly


def area2(a,b,c):
    return (b[2]-a[2])*(c[0]-a[0])-(b[0]-a[0])*(c[2]-a[2])


def triangles(poly):
    for k in range(2,len(poly)):
        tri=np.array([poly[0],poly[k-1],poly[k]],dtype='<f4')
        # Match the precision used by the game and discard collapsed slivers.
        if area2(*tri.astype(float))>.001:yield tri.astype(float)


def rectangle():
    x0,x1,z0,z1=LIMITS
    return (lambda p:p[0]-x0,lambda p:x1-p[0],lambda p:p[2]-z0,lambda p:z1-p[2])


def remove_covered(poly, supports):
    """Subtract only footprints with a real floor at least 150 units lower."""
    keep,core=partition(poly,rectangle())
    if not core:return [poly]
    pending=[core]
    for tri,lo,hi in supports:
        a,b,c=tri
        norm=np.cross(b-a,c-a)
        planes=[lambda p,l=l,r=r:area2(l,r,p) for l,r in ((a,b),(b,c),(c,a))]
        planes.append(lambda p:np.dot(norm,p-a)-150.*norm[1])
        remain=[]
        for piece in pending:
            q=np.asarray(piece)[:,[0,2]]
            if (q.max(0)<=lo).any() or (q.min(0)>=hi).any():
                remain.append(piece);continue
            outer,common=partition(piece,planes)
            remain.extend(outer if common else [piece])
        pending=remain
    return keep+pending


def deck_edges(deck,path):
    # The faces are emitted in two-triangle strips. Extract both actual
    # shoulder polylines, including the randomized stone-edge widths.
    pairs=np.asarray(deck,dtype='<f4').astype(float).reshape(-1,2,3,3)
    first,last=pairs[:,0,[2,0]],pairs[:,1,[1,0]]
    center=first.mean(1)
    # Opposite edge widths vary independently by up to five percent.
    index=np.flatnonzero(np.linalg.norm(center-path[0],axis=1)<30.)
    assert len(index)==1
    begin=int(index[0])
    end=begin
    while np.linalg.norm(last[end].mean(0)-path[-1])>30.:
        end+=1
        assert end<len(pairs) and np.allclose(first[end],last[end-1],atol=.01)
    bank=np.concatenate([first[begin:end+1],last[end:end+1]])[::-1]
    assert (np.diff(bank[:,:,2],axis=0)>0).all()
    if bank[0,0,0]<bank[0,1,0]:bank=bank[:,::-1]
    assert (bank[:,0,0]>bank[:,1,0]).all()
    return bank[:,0],bank[:,1]


def shoulder(poly,east,west):
    # Split at the exact rail stations so the recovered lower terrain cannot
    # leak back beneath the walked deck. Only the east bank needs a tie-in.
    lo,hi=-5750.,-830.
    outer,core=partition(poly,(lambda p:p[2]-lo,lambda p:hi-p[2]))
    if not core:return [poly]
    right=lambda z:np.interp(z,east[:,2],east[:,0])
    left=lambda z:np.interp(z,west[:,2],west[:,0])
    deck_y=lambda z:np.interp(z,east[:,2],east[:,1])
    knots=[lo,-4910.,-3900.,-2100.,-1830.,-1270.,hi]
    knots+=list(east[:,2])+list(west[:,2])
    zs=sorted(set(z for z in knots if lo<=z<=hi))
    for a,b in zip(zs,zs[1:]):
        strip=side(core,lambda p:p[2]-a)
        if strip:strip=side(strip,lambda p:b-p[2])
        if not strip:continue
        outside=side(strip,lambda p:left(p[2])-p[0])
        if outside:outer.append(outside)
        wing=side(strip,lambda p:p[0]-right(p[2]))
        for width in (180.,420.,700.,1000.,1350.,1650.):
            if not wing:break
            band=side(wing,lambda p:right(p[2])+width-p[0])
            wing=side(wing,lambda p:p[0]-right(p[2])-width)
            if not band:continue
            joined=[]
            for x,y,z in band:
                # Reach the deck before the recorded return crosses its lip.
                # The rest of the buried shoulder fades to native elevations.
                along=np.interp(z,[-3900.,-2100.,-1830.,hi],[0.,1.,1.,0.])
                d=max(0.,x-right(z))
                # Even a line just inside the original walk can cross this
                # edge early. Join the entire bend and widen the apron only
                # where the two levels diverge most.
                edge=max(0.,1.-d/700.)
                apron=max(0.,1.-d/1650.)
                taper=np.interp(z,[lo,-4910.,-1270.,hi],[0.,1.,1.,0.])
                weight=taper*(edge+along*(apron-edge))
                joined.append(np.array([x,y+weight*(deck_y(z)-y),z]))
            outer.append(joined)
        if wing:outer.append(wing)
    return outer


def resolve(faces,labels,attrs,deck,groups,path):
    start,stop=groups[2]
    assert start+max(CAP_GROUPS)<stop
    upper={start+i for i in CAP_GROUPS}
    start,stop=groups[6]
    assert start+max(LOW_GROUPS)<stop
    lower={start+i for i in LOW_GROUPS}
    tri=np.asarray(faces)
    x0,x1,z0,z1=LIMITS
    lo,hi=tri.min(1),tri.max(1)
    candidates=np.flatnonzero((hi[:,0]>x0-600)&(lo[:,0]<x1)&(hi[:,2]>z0-40)&(lo[:,2]<-830))
    caps={i for i in candidates if labels[i] in upper and area2(*tri[i])>.1}
    lows={i for i in candidates if labels[i] in lower and area2(*tri[i])>.1}
    assert caps and lows
    supports=[(tri[i],lo[i,[0,2]],hi[i,[0,2]]) for i in sorted(lows)]
    east,west=deck_edges(deck,path)
    out=[];tags=[];records=[]
    for i,t in enumerate(faces):
        if i in caps:
            parts=remove_covered(t,supports)
        elif i in lows and lo[i,0]<17150 and hi[i,0]>12900:
            parts=shoulder(t,east,west)
        else:
            out.append(t);tags.append(labels[i]);records.append(attrs[i]);continue
        for poly in parts:
            for face in triangles(poly):
                out.append(face);tags.append(labels[i]);records.append(attrs[i])
    assert len(out)<65535
    return out,tags,records
