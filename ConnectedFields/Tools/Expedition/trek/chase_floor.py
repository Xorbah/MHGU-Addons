"""Offline Lime chase regression using packed upward ground triangles.

Use the verified collision archive or an exported float32 floor array.
No archive is written. This candidate models a shoulder to test feasibility.
"""
import argparse
from pathlib import Path
import json
import math
import struct
import sys

OBSERVED=((10856.58,26.03,2924.23),(10889.93,67.35,2926.28))
ORIGINAL=((26.033,),(24.593,67.350))
DECK=(20283,20284,20285,20286,20287)

def blend(a,b,t):
    return tuple(x+t*(y-x) for x,y in zip(a,b))

def plane(tri):
    (x,y,z),(x1,y1,z1),(x2,y2,z2)=tri
    u,v=x1-x,z1-z
    m,n=x2-x,z2-z
    d=u*n-v*m
    gx=((y1-y)*n-(y2-y)*v)/d
    gz=((y2-y)*u-(y1-y)*m)/d
    return gx,gz,y-gx*x-gz*z

def at(tri,x,z):
    gx,gz,b=plane(tri)
    return gx*x+gz*z+b

def area(a,b,c):
    return (b[2]-a[2])*(c[0]-a[0])-(b[0]-a[0])*(c[2]-a[2])

def heights(faces,x,z):
    p=(x,0,z)
    return sorted(set(round(at(t,x,z),5) for t in faces
        if all(area(t[i-1],t[i],p)>=-0.001 for i in range(3))))

def clip(poly,fn):
    out=[]
    for i,b in enumerate(poly):
        a=poly[i-1]
        h,k=fn(a),fn(b)
        if h*k<0:
            out.append(blend(a,b,h/(h-k)))
        if k>=0:out.append(b)
    return out

def cut(tri,planes):
    """Subtract a convex footprint, retaining the old planes outside it."""
    poly=list(tri)
    for fn in planes:
        if len(poly)<3:return
        outside=clip(poly,lambda p:-fn(p))
        for i in range(2,len(outside)):
            face=(outside[0],outside[i-1],outside[i])
            if area(*face)>.001:yield face
        poly=clip(poly,fn)

def prototype(t):
    # Follow the two adjoining native edge segments through B. The shoulder
    # ends at D on the existing vertical wall. No native vertex is moved.
    b,_,a=t[3016]
    bb,c,_=t[3404]
    assert b==bb and c==t[2610][2]
    dx=t[2610][0][0]
    d=(dx,at(t[20283],dx,c[2]),c[2])
    def edge(i,j,z):
        p,q=t[i][j],t[i][(j+1)%3]
        return blend(p,q,(z-p[2])/(q[2]-p[2]))
    e=edge(20283,0,a[2])
    f=(a[0],at(t[20286],a[0],2808.),2808.)
    ef=lambda p:area(e,f,p)
    seam0,seam1=t[20285][0:2]
    g=blend(seam0,seam1,ef(seam0)/(ef(seam0)-ef(seam1)))
    assert e[0]<g[0]<f[0]
    # Retain the center deck. East of A, only cut the hidden portion
    # where it intersects the room's ground above the original deck.
    bounds=(lambda p:p[2]-f[2],lambda p:c[2]-p[2],
            lambda p:-area(d,e,p),lambda p:-ef(p))
    assert all(fn((10880.,0.,2924.))>0 for fn in bounds)
    old=[q for i in DECK for q in cut(t[i],bounds)]
    strip=[]
    for p,q,r in ((a,b,c),(a,c,e),(c,d,e),(a,e,g),(a,g,f)):
        strip.append((p,q,r) if area(p,q,r)>0 else (p,r,q))
    assert max(math.hypot(*plane(face)[:2])for face in strip)<.45
    return old,strip

def f32(tri):
    return tuple(struct.unpack('<3f',struct.pack('<3f',*p)) for p in tri)

def area_loss(tri,new):
    # Subtract all retained triangles from each originally occupied footprint.
    remaining=[tri]
    for q in new:
        planes=[lambda p,a=q[j-1],b=q[j]:area(a,b,p) for j in range(3)]
        pieces=[]
        for part in remaining:
            common=part
            for fn in planes:
                common=clip(common,fn)
                if len(common)<3:break
            if len(common)>=3:pieces.extend(cut(part,planes))
            else:pieces.append(part)
        remaining=pieces
        if not remaining:break
    return sum(area(*v)/2 for v in remaining)

def controls(t,before,old,strip,room):
    # Double-precision footprint proof, then a separate float32 height grid.
    exact=old+strip+room
    lost=sum(area_loss(t[i],exact) for i in DECK)
    assert lost<.01
    rounded=[f32(tri) for tri in old+strip]+room
    peak=worst_drop=0.
    samples=unchanged=0
    for x in range(10390,11150,10):
        for z in range(2790,3300,10):
            u=heights(before,x,z)
            v=heights(rounded,x,z)
            assert u and v
            peak=max(peak,max(v)-max(u))
            worst_drop=max(worst_drop,max(u)-max(v))
            samples+=1
    assert worst_drop<.002
    # Distance along the travel_21 centerline is irrelevant here. The
    # generated shoulder begins at Z=2808. Probe the center and a 200-unit
    # offset on both sides along the three local registered trail segments.
    center=[(9890,2590),(10500,2600),(11100,2580),(15700,3500)]
    for a,b in zip(center,center[1:]):
        dx,dz=b[0]-a[0],b[1]-a[1]
        for x in range(10260,11351,10):
            if not a[0]<=x<b[0]:continue
            z=a[1]+dz*(x-a[0])/dx
            for offset in range(-200,201,25):
                u,v=x-offset*dz/math.hypot(dx,dz),z+offset*dx/math.hypot(dx,dz)
                if not 10390<=u<11125:continue
                h,k=heights(before,u,v),heights(rounded,u,v)
                assert h and k and abs(max(h)-max(k))<.002
                unchanged+=1
    assert unchanged>1000
    return dict(footprint_loss=lost,sampled_after_float32=samples,
                max_top_loss=round(worst_drop,5),max_top_lift=round(peak,4),
                center_and_offsets_unchanged=unchanged)

def run(t):
    if not __debug__:
        raise RuntimeError("Run without -O so all geometry checks execute.")
    """Input is FloorRoutes(...).t on the original, pinned converted archive."""
    t=[tuple(tuple(map(float,p))for p in face)for face in t]
    region=[i for i,tri in enumerate(t) if max(p[0]for p in tri)>=10250 and min(p[0]for p in tri)<=11200
            and max(p[2]for p in tri)>=2260 and min(p[2]for p in tri)<=3350]
    before=[t[i]for i in region]
    old,strip=prototype(t)
    room=[t[i]for i in region if i not in DECK]
    after=room+[f32(tri)for tri in old+strip]
    def sample(faces):
        values=[heights(faces,x,z)for x,y,z in OBSERVED]
        line=[heights(faces,x,z)for x,y,z in (blend(*OBSERVED,k/160)for k in range(161))]
        assert all(line)
        return dict(poses=values,rise=round(max(values[1])-max(values[0]),4),
                    worst_substep=round(max(abs(max(a)-max(b))for a,b in zip(line,line[1:])),5))
    a,b=sample(before),sample(after)
    for actual,expected in zip(a["poses"],ORIGINAL):
        assert len(actual)==len(expected) and all(abs(x-y)<.002 for x,y in zip(actual,expected))
    assert a["rise"]>41 and a["worst_substep"]>40
    assert 0<b["rise"]<6 and b["worst_substep"]<.25
    assert all(len(v)==1 for v in b["poses"])
    return dict(observed_frames=[14426,14427],observed=OBSERVED,original=a,prototype=b,
                generated_indices=DECK,retained_pieces=len(old),
                patch_grades=[round(math.hypot(*plane(face)[:2]),5) for face in strip],
                controls=controls(t,before,old,strip,room),
                status="Offline profile only. No visual or in-game validation.")

def load(path):
    return [(p[:3],p[3:6],p[6:])for p in struct.iter_unpack('<9f',path.read_bytes())]

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    src=p.add_mutually_exclusive_group(required=True)
    src.add_argument('--ground',type=Path)
    src.add_argument('--collision',type=Path)
    p.add_argument('--tools',type=Path)
    args=p.parse_args()
    if args.ground:
        t=load(args.ground)
    else:
        if args.tools:sys.path.insert(0,str(args.tools.resolve()))
        from travel_floor import FloorRoutes
        t=FloorRoutes(args.collision).t
    print(json.dumps(run(t),indent=2))
