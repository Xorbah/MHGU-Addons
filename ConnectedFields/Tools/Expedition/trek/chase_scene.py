"""Compare the Area 2 pursuit shoulder with the installed night scenery.

The prototype is evaluated in memory. No collision or scenery is installed.
"""
from pathlib import Path
from hashlib import sha256
import argparse
import json
import math
import sys

import numpy as np
import chase_floor as c

SCENE_SHA = '19f3d4bdf3062f1f7296b7dc0cdee1e0c737414be0c467488de0de916ef42931'
ORIGINS = {1:(0.,0.,0.),2:(15000.,-80.,4350.)}
SLOTS = {1:(72,89,73,93),2:(30,53,55)}


def decode(m,q):
    start=q['streamOff']+q['stride']*q['vertexStart']
    raw=np.ndarray((q['numVertices'],q['stride']),'u1',buffer=m['vb'],offset=start)
    vs=raw[:,:12].copy().view('<f4').astype(float)
    idx=np.frombuffer(m['ib'],'<u2',count=q['numIndices'],offset=2*q['indexStart'])
    strips=np.lib.stride_tricks.sliding_window_view(idx,3)
    a,b,c=strips.T
    valid=(strips.max(1)<65535)&(a!=b)&(a!=c)&(b!=c)
    j=np.arange(len(idx))
    parity=(j-np.maximum.accumulate(np.where(idx==65535,j+1,0)))[:-2]
    corners=strips[valid].astype(int)-q['vertexStart']
    odd=parity[valid]%2==1
    corners[odd]=corners[odd][:,[1,0,2]]
    assert q['prim']==4 and not q['indexValueOffset'] and np.all((corners>=0)&(corners<len(vs)))
    return raw,vs,corners

def near(f):
    return np.where((f.max(1)>[10200,-470,2320]).all(1)&(f.min(1)<[11600,550,3800]).all(1))[0]


def read_inputs(collision, scenery):
    import arcpack
    import mod
    from travel_floor import FloorRoutes
    binary=scenery.read_bytes()
    if sha256(binary).hexdigest()!=SCENE_SHA:
        raise ValueError("Unexpected night scenery. Audit the original mesh slots before testing a new stage.")
    g=FloorRoutes(collision)
    t=[tuple(map(tuple,tri)) for tri in g.t.tolist()]
    data={'g':dict(f=near(g.t).tolist())}
    for name,kind,blob in arcpack.read(binary)[1]:
        if kind!=1486968918 or name[-7:] not in ('m01a01n','m01a02n'):
            continue
        a=int(name[-3:-1])
        m=mod.parse(blob)
        for j in SLOTS[a]:
            raw,xyz,ix=decode(m,m['mesh_list'][j])
            xyz+=ORIGINS[a]
            h=near(xyz[ix])
            data[f'{a}/{j}']=dict(f=h.tolist(),xyz=xyz[ix[h]].tolist())
    return t,data


def fan(poly):
    return [(poly[0],poly[i-1],poly[i]) for i in range(2,len(poly)) if c.area(poly[0],poly[i-1],poly[i])>.001]

def overlap(s,t):
    for i in range(3):
        s=c.clip(s,lambda p:c.area(t[i-1],t[i],p))
    return s if fan(s) else []

def residual(base,skin):
    # Within an overlap the signed mismatch is affine, so inspect the polygon corners.
    return max([(round(abs(y-c.at(t,x,z)),4),round(x,3),round(z,3))
                for s in base for t in skin for x,y,z in overlap(s,t)],default=None)

def run(t,data):
    old,strip=c.prototype(t)
    def visual(k):
        return [face for face in data[k]['xyz'] if c.area(*face)>.001]
    def face(k,j):
        return data[k]['xyz'][data[k]['f'].index(j)]
    A,C,B=strip[0]
    D=face('2/55',246)[0] # Native A02 toe. Distinct from the prototype's western D.
    R,N,_=face('2/55',240)
    K=t[3404][2]
    native=visual('2/55')+visual('2/30')+visual('2/53')
    opaque=native+visual('1/72')+visual('1/89')+visual('1/73')+visual('1/93')
    wedge=(A,B,D)
    wings=[(B,C,N),(B,N,R)]
    skin=opaque+strip+[wedge]
    floor=old+strip+[t[i] for i in data['g']['f'] if i not in c.DECK]
    assert all(c.area(*q)>0 for q in [wedge,*wings])
    def heights(s,p):
        x,_,z=p
        return max(c.heights(s,x,z),default=None)
    def probe(p):
        return dict(xz=[p[0],p[2]],prototype=heights(floor,p),original=heights(opaque,p),
                    shoulder=heights(opaque+strip,p),wedge=heights(skin,p),wings=heights(skin+wings,p))
    def inside(p):
        return c.area(C,K,p)/math.hypot(C[0]-K[0],C[2]-K[2])
    assert inside((11050,0,3190))>140
    # The wall intersects the N-U edge on the native cliff above the collision.
    n,U,_=face('2/30',147)
    assert n==N
    M=c.blend(N,U,inside(N)/(inside(N)-inside(U)))
    J=(M[0],c.at(t[3404],M[0],M[2]),M[2])
    lip=(C,J,N)
    assert c.area(*lip)>0 and inside(N)<18
    def unsupported(margin,extra):
        return round(sum(c.area_loss(q,native+extra) for j in (3404,3418)
                         for q in fan(c.clip(t[j],lambda p:inside(p)-margin))),3)
    profiles={}
    for offset in (-100,-50,0,50,100,150,200,250):
        samples=[]
        for x in range(10420,11301,2):
            a,b=c.OBSERVED
            z=a[2]+(x-a[0])*(b[2]-a[2])/(b[0]-a[0])+offset
            p=(x,0,z)
            s=probe(p)
            samples.append([round(s['prototype']-s[k],3) for k in ('original','shoulder','wedge','wings')])
        profiles[offset]=np.max(np.abs(samples),axis=0).tolist()
    rim=strip[3]
    # The retained deck seam E-G is kinked at the old 20284/20285 diagonal.
    seam=max(abs(c.at(q,x,z)-y) for q in (t[20284],t[20285]) for x,y,z in overlap(strip[3],q)
             if abs(c.area(rim[1],rim[2],(x,y,z)))<.01)
    assert unsupported(0,wings+[lip])<.01
    return dict(status="Modeled surfaces only. Unreleased and unverified in play.",poses=[probe(p) for p in c.OBSERVED],hidden_probe=probe((11050,0,3190)),
                wall_clearance=round(inside((11050,0,3190)),3),
                native_wedge_area=round(c.area(*wedge)/2,3),
                peak_mismatch_then_x_z=dict(wedge=residual([t[3016],t[2984]],[wedge]),
                    inherited_bank=residual([t[3016],t[2984]],visual('2/55')),
                    wings=residual([t[3404],t[3418]],wings)),
                upper_ground_unskinned_area_by_clearance={k:[unsupported(k,[]),unsupported(k,wings)]
                                                       for k in (0,20,50,90,140,180)},
                wings=wings,wall_lip=lip,vertical_closure=(N,J,M),
                unskinned_with_lip=unsupported(0,wings+[lip]),lip_grade=math.hypot(*c.plane(lip)[:2]),
                EG_seam_error=round(seam,4),AF_step_at_F=round(A[1]-strip[4][1][1],4),
                profile_columns=['original','shoulder','shoulder + native wedge','shoulder + native wedge + wings'],
                profile_peak_abs_gap_2_unit_stride_by_Z_offset=profiles)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--collision',type=Path,required=True)
    parser.add_argument('--scenery',type=Path,required=True)
    parser.add_argument('--tools',type=Path,required=True)
    args=parser.parse_args()
    if not __debug__:
        parser.error("Run without -O so geometry checks execute")
    sys.path.insert(0,str(args.tools.resolve()))
    result=run(*read_inputs(args.collision,args.scenery))
    assert all(abs(r['prototype']-r['wings'])<1. for r in result['poses'])
    assert result['upper_ground_unskinned_area_by_clearance'][90][1]<.01
    assert result['peak_mismatch_then_x_z']['wings'][0]<1.
    assert result['profile_peak_abs_gap_2_unit_stride_by_Z_offset'][0][-1]<10.
    assert result['unskinned_with_lip']<.01 and result['lip_grade']<.45
    print(json.dumps(result,indent=2,allow_nan=False))


if __name__=='__main__':
    main()
